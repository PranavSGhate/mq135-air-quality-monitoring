"""
Browser tests for dashboard/index.html.

No Arduino is needed: a mock Web Serial port (defined below, injected only
into the test browser) feeds hand-written serial lines into the page. The
values are test inputs for the parser and UI, not sensor data.

Run:
    pip install -r tests/requirements.txt
    python -m playwright install chromium
    pytest -v tests/

Optional environment variables:
    CHROME_PATH   use an installed Chrome/Chromium instead of Playwright's
    CHARTJS_FILE  serve Chart.js from this local file instead of the CDN (offline runs)
"""
import os
import pathlib

import pytest
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = (ROOT / "dashboard" / "index.html").as_uri()

MOCK_SERIAL = r"""
(() => {
  class FakePort extends EventTarget {
    constructor() { super(); this.isOpen = false; this.readable = null; }
    async open({ baudRate }) {
      if (this.isOpen) throw new DOMException('The port is already open.', 'InvalidStateError');
      this.isOpen = true; window.__openedBaud = baudRate;
      this.readable = new ReadableStream({ start: c => { this._ctrl = c; } });
    }
    async close() {
      if (this.readable && this.readable.locked) throw new TypeError('Cannot close a port whose readable stream is locked.');
      this.isOpen = false; window.__closeCount = (window.__closeCount || 0) + 1;
    }
  }
  const serial = new EventTarget();
  const port = new FakePort();                 // like real Chrome: same device -> same SerialPort object
  serial.requestPort = async () => port;
  serial.getPorts = async () => [port];
  Object.defineProperty(Navigator.prototype, 'serial', { get: () => serial, configurable: true });
  window.__feed = text => port._ctrl.enqueue(new TextEncoder().encode(text));
  window.__unplug = () => {
    port._ctrl.error(new DOMException('The device has been lost.', 'NetworkError'));
    port.isOpen = false;
    const ev = new Event('disconnect');
    Object.defineProperty(ev, 'target', { value: port });
    serial.dispatchEvent(ev);
  };
})();
"""


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        b = p.chromium.launch(**kw)
        yield b
        b.close()


def open_page(browser, mock=True, block_chartjs=False, viewport=(1440, 900)):
    ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]}, accept_downloads=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/fonts.googleapis.com/**", lambda r: r.abort())
    if block_chartjs:
        page.route("**/chart.umd.min.js", lambda r: r.abort())
    elif os.environ.get("CHARTJS_FILE"):
        page.route("**/chart.umd.min.js", lambda r: r.fulfill(path=os.environ["CHARTJS_FILE"],
                                                               content_type="application/javascript"))
    if mock:
        page.add_init_script(MOCK_SERIAL)
    page.on("dialog", lambda d: d.accept())
    page.goto(PAGE)
    page.wait_for_load_state("load")
    return page, errors


def text(page, sel):
    return page.locator(sel).inner_text().strip()


def test_starts_empty_without_simulated_data(browser):
    page, errors = open_page(browser)
    page.wait_for_timeout(2500)                     # the old demo mode would have produced readings by now
    assert text(page, "#gaugeVal") == "—"
    assert text(page, "#readingsCount") == "0"
    assert text(page, "#gaugeLabel") == "NO DATA"
    assert page.evaluate("readings.length") == 0
    assert not errors


def test_live_serial_parsing_and_categories(browser):
    page, errors = open_page(browser)
    page.click(".nav-item[data-page='connection']")
    page.select_option("#baudRate2", "115200")      # selector on the setup page must be honoured
    page.click("#btnConnect2")
    page.wait_for_function("window.__openedBaud !== undefined")
    assert page.evaluate("window.__openedBaud") == 115200
    assert page.locator("#btnConnect2").is_disabled()
    page.click(".nav-item[data-page='dashboard']")
    assert text(page, "#statusText").startswith("Arduino Connected") or "waiting" in text(page, "#statusText")

    page.evaluate("""
      __feed('MQ135 warming up\\n');      // banner: the 135 must not become a reading
      __feed('AQI:143\\r\\n');
      __feed('AQI Value: 320\\n');
      __feed('360\\n');
      __feed('AQI: GOOD\\n');             // category text only, no number
      __feed('2000\\n');                  // outside 0-1023
      __feed('-1\\n');
      __feed('AQ'); __feed('I:150\\n');   // line split across two chunks
    """)
    page.wait_for_function("readings.length === 4")
    assert page.evaluate("readings.map(r => r.val)") == [143, 320, 360, 150]
    assert page.evaluate("readings.map(r => r.cat)") == ["GOOD", "MODERATE", "POOR", "GOOD"]
    assert text(page, "#gaugeVal") == "150"
    assert text(page, "#gaugeLabel") == "GOOD"
    assert text(page, "#maxVal") == "360"
    assert page.locator("#alertArea .alert-item").count() == 4
    log = text(page, "#serialLog")
    assert "[RX] MQ135 warming up" in log and "[IGNORED]" in log

    page.click(".nav-item[data-page='chart']")
    assert text(page, "#avgVal") == str(round((143 + 320 + 360 + 150) / 4))
    assert text(page, "#minVal") == "143"
    assert text(page, "#goodPct") == "50%" and text(page, "#poorPct") == "25%"
    assert page.evaluate("fullChart.data.datasets[0].data.length") == 4
    assert not errors


def test_disconnect_releases_port_and_reconnect_works(browser):
    page, errors = open_page(browser)
    page.click("#btnConnect")
    page.wait_for_function("window.__openedBaud !== undefined")
    page.evaluate("__feed('200\\n')")
    page.wait_for_function("readings.length === 1")
    page.click("#btnDisconnect")
    page.wait_for_function("document.getElementById('statusText').textContent === 'Disconnected'")
    assert page.evaluate("window.__closeCount") == 1          # port really closed
    assert "Disconnected" in text(page, "#gaugeDesc")          # last value marked as stale
    page.click("#btnConnect")
    page.wait_for_function("document.getElementById('btnDisconnect').disabled === false")
    page.evaluate("__feed('210\\n')")
    page.wait_for_function("readings.length === 2")
    assert not errors


def test_unplugged_device_is_detected(browser):
    page, errors = open_page(browser)
    page.click("#btnConnect")
    page.wait_for_function("window.__openedBaud !== undefined")
    page.evaluate("__feed('250\\n')")
    page.wait_for_function("readings.length === 1")
    page.evaluate("__unplug()")
    page.wait_for_function("document.getElementById('statusText').textContent === 'Disconnected'")
    assert page.locator("#btnConnect").is_enabled()
    assert "unplugged" in text(page, "#serialLog") or "lost" in text(page, "#serialLog")
    assert not errors


def test_csv_export_then_import_round_trip(browser, tmp_path):
    page, errors = open_page(browser)
    page.click("#btnConnect")
    page.wait_for_function("window.__openedBaud !== undefined")
    page.evaluate("__feed('120\\n310\\n400\\n')")
    page.wait_for_function("readings.length === 3")
    page.click(".nav-item[data-page='history']")
    with page.expect_download() as dl:
        page.click("text=Export CSV")
    csv_path = tmp_path / "export.csv"
    dl.value.save_as(csv_path)
    lines = csv_path.read_text().splitlines()
    assert lines[0] == "index,timestamp_iso,time,adc_value,category,voltage_est_v,source"
    assert [l.split(",")[3] for l in lines[1:]] == ["120", "310", "400"]
    assert lines[1].endswith(",live_serial")

    page2, errors2 = open_page(browser)
    page2.set_input_files("#csvInput", str(csv_path))
    page2.wait_for_function("readings.length === 3")
    assert page2.locator("#sourceBadge").is_visible()
    assert text(page2, ".gauge-wrap .panel-title").upper() == "LAST LOGGED READING"
    assert text(page2, "#gaugeVal") == "400"
    assert page2.evaluate("readings.every(r => r.ts instanceof Date)")
    assert not errors and not errors2


def test_imports_csv_in_original_export_format(browser, tmp_path):
    legacy = tmp_path / "legacy.csv"
    legacy.write_text("#,Time,AQI Value,Category,Voltage (est.V)\n1,4:10:01 PM,180,GOOD,0.880\n"
                      "2,4:10:02 PM,abc,GOOD,0\n3,4:10:03 PM,330,MODERATE,1.613\n")
    page, errors = open_page(browser)
    page.set_input_files("#csvInput", str(legacy))
    page.wait_for_function("readings.length === 2")
    assert page.evaluate("readings.map(r => r.val)") == [180, 330]
    assert "1 invalid rows skipped" in text(page, "#serialLog")
    assert not errors


def test_works_without_chartjs(browser):
    page, errors = open_page(browser, block_chartjs=True)
    page.click("#btnConnect")
    page.wait_for_function("window.__openedBaud !== undefined")
    page.evaluate("__feed('222\\n')")
    page.wait_for_function("readings.length === 1")
    assert text(page, "#gaugeVal") == "222"
    assert "Chart library could not be loaded" in page.content()
    assert not errors


def test_unsupported_browser_warns(browser):
    page, errors = open_page(browser, mock=False)
    has_serial = page.evaluate("'serial' in navigator")
    if not has_serial:
        assert "no Web Serial support" in text(page, "#serialLog")
    assert not errors


@pytest.mark.parametrize("width", [375, 768, 1024, 1440])
def test_responsive_no_horizontal_overflow(browser, width):
    page, errors = open_page(browser, viewport=(width, 900))
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 0, f"page overflows horizontally by {overflow}px at {width}px"
    assert not errors
