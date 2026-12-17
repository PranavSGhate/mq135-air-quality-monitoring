# Working Principle

## 1. The MQ135 sensor

The MQ135 is a **metal-oxide (MOS) gas sensor**. Its sensing element is a tin-dioxide (SnO₂) layer kept hot by a built-in heater.

- In clean air, oxygen adsorbed on the hot SnO₂ surface traps free electrons, so the layer's resistance (**Rs**) is high.
- When reducing gases are present, they react with that adsorbed oxygen and release the electrons, so **Rs falls**.

The manufacturer's datasheet lists sensitivity to several gases, including ammonia (NH₃), nitrogen oxides (NOₓ), alcohol, benzene, smoke and CO₂. **The sensor cannot tell these gases apart.** It responds to the combined effect of everything present, which is why it's described as a general "air quality" sensor rather than a single-gas meter.

## 2. From resistance to a voltage

Common MQ135 breakout modules put Rs in series with a fixed load resistor (**RL**), forming a voltage divider. The analog output (**AOUT**) is the voltage across RL:

```
Vout = Vcc × RL / (Rs + RL)
```

When gas concentration rises, Rs falls and **Vout rises**. Most modules also have a comparator with a trimmer potentiometer that drives a digital output (**DOUT**). This project uses only **AOUT**.

## 3. Digitising on the Arduino Uno

AOUT is wired to **A0**. With the Uno's default 5 V reference, `analogRead()` returns a 10-bit integer:

```
reading = round(Vout / 5 V × 1023)        // 0 … 1023
```

This raw count is the value the firmware shows on the OLED and sends over USB serial. The dashboard's "est. voltage" figure simply reverses this formula, assuming a 5 V reference.

## 4. Why the readings are not PPM or AQI

Converting the reading into a gas concentration would require all of the following. **None of them are implemented in this project.**

1. **Calibration (R0).** Measure Rs in known clean air after a long heater burn-in to obtain R0.
2. **The datasheet curve.** Map Rs/R0 to PPM using the log-log curve for one specific target gas. This assumes that gas is the only one present.
3. **Environmental compensation.** Correct for temperature and humidity, because both shift Rs. (The DHT11 in the circuit diagram could provide this, but it isn't read.)
4. **Validation.** Compare the results against a reference instrument.

A real Air Quality Index, such as the US EPA or India CPCB scales, is something else again. It's calculated from measured concentrations of specific pollutants (PM2.5, PM10, O₃, NO₂, SO₂, CO, …) averaged over defined time windows. A single MOS sensor can't produce it.

**So this project treats the reading as a relative indicator.** Higher counts mean more reactive gas than at lower counts, for the same sensor under similar conditions.

## 5. Categories used in this project

| Category | Raw ADC range | Meaning |
|---|---|---|
| Good | 0 – 299 | below the project's Moderate threshold |
| Moderate | 300 – 349 | elevated relative to Good |
| Poor | 350 – 1023 | at or above the project's Poor threshold |

These thresholds are **project-defined**. They should be set by observing the sensor in your own environment, for example by comparing readings in a ventilated room with readings near a known source. Keep the values in the firmware and in `dashboard/index.html` (`THRESH_MODERATE`, `THRESH_POOR`) identical.

## 6. Practical notes

- **Warm-up:** readings drift while the heater reaches operating temperature. The datasheet specifies a preheat period before stable operation, so ignore early readings or note them as such.
- **Power:** the heater draws noticeably more current than the logic. Use a stable 5 V supply.
- **Placement:** keep the sensor away from direct airflow from fans and from the board's own warm components.
- **Sensor-to-sensor variation:** two MQ135 units in the same air can give different raw counts. Thresholds don't automatically carry over from one unit to another.

## 7. End-to-end data flow

1. The MQ135's Rs changes with the gas present.
2. The voltage divider turns that into **AOUT**, which feeds **A0** on the Uno.
3. `analogRead()` converts it to a count between 0 and 1023.
4. The firmware sends that count to two places:
   - **The OLED (I²C):** shows the value and its category.
   - **USB serial:** prints a line such as `AQI:143`.
5. The browser receives the line through the **Web Serial API**. The dashboard parses it, sorts it into a category, then updates the gauge, cards, charts, alerts and log. The session can be exported as CSV.
