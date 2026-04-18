
## Volumetric Mass-Transfer Coefficient

> **Domain Context:**
> The Bioreactor Telemetry stream provides `timestamp` (seconds), `temp` (Celsius), and `do` (Dissolved Oxygen %). Because of sensor noise, the `do` column contains random `NaN` (null) values. 

**Calculation Requirements for Volumetric Mass-Transfer Coefficient ($k_L a$):**

To calculate the final aggregate $k_L a$ for a given data batch, you must implement the following pipeline exactly as specified:

1. **Interpolation:**
   Use SciPy to perform linear interpolation on the `do` data array to fill in the `NaN` gaps based on the `timestamp`. 

2. **The $k_L a$ Vectorized Calculation:**
   We are using a modified Dynamic Method. For every time-step $t$, calculate the instantaneous $k_L a_{inst}$ using the following formula:
   
   $$k_L a_{inst} = \left( \frac{\ln(C^* - C_{t-1}) - \ln(C^* - C_t)}{\Delta t} \right) \times 1.024^{(T_t - 20)}$$

   *Where:*
   *   $C^*$ = Saturation DO constant (Assume $C^* = 100.0$)
   *   $C_t$ = The interpolated Dissolved Oxygen at the current time step.
   *   $C_{t-1}$ = The interpolated Dissolved Oxygen at the *previous* time step.
   *   $\Delta t$ = The time difference between the current and previous step (in hours; note that your timestamp is in seconds, so convert accordingly).
   *   $T_t$ = The temperature at the current time step.

3. **Aggregation:**
   The final metric exposed to the `YieldDashboard` should simply be the median of the valid instantaneous $k_L a$ values in the current batch (ignoring infinite values or the first row where $t-1$ does not exist).