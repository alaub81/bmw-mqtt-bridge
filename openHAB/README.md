# BMW vehicle widgets for openHAB MainUI

`bmw-vehicle-widgets.yml` contains two reusable comfort widgets.
`bmw_vehicle_comfort_list` is a list widget and `bmw_vehicle_comfort_card`
is a standalone vehicle card. Both display data from Items you select.
Their tags are `bmw`, `vehicle`, and `comfort`, plus `list-item` or `card`.

## Installation

Copy the file to `$OPENHAB_CONF/yaml/bmw-vehicle-widgets.yml` and reload MainUI.
The file has `version: 1` and both definitions under `widgets:`. When upgrading
from `vehicle-comfort-file-config.yml`, replace the old file to avoid duplicate
UIDs. The old **BMW Widget-Test** page is removed from the file configuration.
The widget UIDs remain compatible with existing assignments and instances.

On a vehicle Equipment group, use **Add Metadata** to select the **Default
List Widget** or **Default Standalone Widget**. Set the vehicle name, drive type
and the Items to display. You can also place a widget instance on a MainUI layout
page. File-based definitions are read-only and their instances are configurable.
`vehicleGroup` records the association. Measurement Items are selected explicitly.
MainUI may still show the group heading and individual semantic Point Items.

## Individual import in MainUI

Under **Developer Tools → Widgets → +**, create a widget, replace its full YAML
with the appropriate import, and save. Use one installation method per UID.

### List widget

[Import bmw_vehicle_comfort_list](imports/bmw_vehicle_comfort_list.yaml) contains
the list widget and its UID. Assign it as the vehicle group's **Default List
Widget**. Set at least `vehicleName`, `driveType`, and one measurement Item.
Remove individual Point Items from the automatic view separately if needed.

### Vehicle card

[Import bmw_vehicle_comfort_card](imports/bmw_vehicle_comfort_card.yaml) contains
the card and its UID. Use it as the **Default Standalone Widget** or on a layout
page. Set the vehicle name, drive type, and Items, then tap the card to open details.

### From the broker to the widget

1. Install a compatible MQTT binding with Homie support and connect an MQTT Broker
   Bridge to your local broker.
2. Set `BMB_MQTT_HOMIE=1` and recreate the bridge container.
3. Add the discovered vehicle from the Inbox after a valid BMW message arrives.
4. Link channels to Items with the units below. Link `telemetry#lastUpdate` to a
   DateTime Item using the default profile.
5. Install a widget and select those Items in the instance. Leave unused
   parameters empty. Unknown opening values appear as unknown.

### Canonical source and generated imports

Edit `bmw-vehicle-widgets.yml` and regenerate individual imports using Python and
PyYAML from the test requirements:

```bash
.lint-venv/bin/python openHAB/generate_imports.py
.lint-venv/bin/python openHAB/generate_imports.py --check
```

The generator operates on the local files.

## Visibility

Range, battery, fuel, lock and charge status, charge target, remaining charge
time, power, tire warnings, openings, odometer and receipt time appear when their
Item parameters are set. Each tire is optional. The tire pressure section is
hidden when no pressure Items are set. Windows and doors can open the details
panel independently of tire pressure.

When a configured Item has no valid value, the widget shows `—` or an unknown
status. Valid zeroes are displayed. Battery and charge fields apply to electric
or plug-in hybrid vehicles, and fuel fields apply to diesel, petrol or plug-in
hybrid vehicles. The vehicle name and drive type stay visible.

Battery and fuel bars are red below 10%, yellow from 10% to below 30%, orange
from 30% through 70%, and green above 70%. The percentage also appears as text.
Invalid percentages and values beyond 0–100 produce no bar.

## Wallbox charging power

Select your power meter Item at **Energie und Kilometer → Ladeleistung Wallbox
(W / kW)** (`chargingPowerItem`). The widget accepts W, kW and unitless numbers,
converts kW to W and interprets unitless numbers as W. Energy and current units
such as Wh, kWh and A are rejected. For example, `7.2 kW` appears as
**Ladeleistung: 7.200 W**.

Power stays visible at zero. The per-instance **Standby-Grenze Wallbox (W)**
(`chargingPowerStandbyWatts`) defaults to 10 W. Values at or below the threshold
display as `0 W`. Higher values are displayed in full. Power is independent of
`chargingItem`. A wallbox can draw power while the vehicle is idle.

## Values and states

### Charging cable icon

Under **Status und Empfangszeit → Ladekabel angeschlossen**, select
`chargingCableItem`. Electric and plug-in hybrid widgets display a plug to the
left of charge status and power. On narrow screens the row wraps. A green plug
means connected, a muted crossed-out plug means disconnected, and an orange
question mark means unknown. The full state is available as a tooltip and to
screen readers.

The icon appears whenever the cable Item is configured, including when the
status and power Items are absent. Charge status and the wallbox standby
threshold operate independently of the cable state.

By default, `ON`, `TRUE`, `CONNECTED`, and `PLUGGED_IN` mean connected.
`OFF`, `FALSE`, `DISCONNECTED`, and `UNPLUGGED` mean disconnected.
Use **Ladekabel: angeschlossen** (`chargingCableConnectedStates`) and
**Ladekabel: getrennt** (`chargingCableDisconnectedStates`) to map the raw
states. Case and surrounding whitespace are ignored. Missing, unmapped,
`NULL` and `UNDEF` states remain unknown. Connected takes priority if a
value is in both lists.

| Parameter | Expected Item state |
| --- | --- |
| `driveType` | `EV`, `DIESEL`, `ICE` (petrol), or `PHEV` |
| `batteryItem`, `fuelItem`, `chargeTargetItem` | Percentage, for example `72` or `72 %` |
| `rangeItem`, `electricRangeItem`, `mileageItem` | Kilometres, for example `312` or `312 km` |
| `chargeRemainingItem` | Minutes, for example `24` or `24 min` |
| `chargingPowerItem` | W or kW, for example `7200 W` or `7.2 kW` |
| `lockItem` | Default `ON` locked, `OFF` unlocked. Configurable. |
| `chargingItem` | Default `ON` charging, `OFF` idle. Configurable. |
| `windowItems`, `doorItems` | Multiple individual windows, doors and boot. Switch, Contact or String. |
| `openingsItem` | Fallback. `ON` for at least one open, `OFF` for all monitored openings closed. |
| `tireWarningItem` | `ON` warning reported, `OFF` no warning reported |
| Four tire pressure Items | `Number:Pressure`, for example `290 kPa` or `2.9 bar`. Displayed in bar. |
| `lastUpdateItem` | DateTime linked to Homie `telemetry#lastUpdate` |

Lock and charge status accept configured raw values, for example
`lockedState: LOCKED` and `unlockedState: UNLOCKED` for String Items.
Widgets send no vehicle commands.

Tire pressures in bar, kPa, Pa, hPa, MPa and psi are converted to bar and shown
with two decimal places. The raw unit overrides `items.unit`. For unitless Items
use **Reifendruck-Einheit bei Werten ohne Einheit**. The default is bar. Choose
kPa if BMW sends a unitless kPa value. `Number:Pressure` with `unit: kPa` is
recommended. A State Description of `%.2f bar` can format the usual openHAB
display. The widget converts the raw value independently. Select a separate
tire warning Item to display warnings.

Supply numeric Items in the units shown above and use a decimal point in raw
states. The widget formats its display in German. The charging power, tire
pressure and energy fields handle the conversions described in this guide.

**Letzter Empfang** displays the bridge receipt time of the last valid BMW
message. Partial updates can leave individual values older than that time.
Lock status shows the last reported value. Link **Last update**
(`telemetry#lastUpdate`) to a DateTime Item with the default profile, then
select it as `lastUpdateItem`. The underlying MQTT topic is
`homie/bmw-<lowercase-VIN>/telemetry/lastUpdate`. A JSONPath transform or a
timestamp profile is unnecessary.

## Windows, doors and boot

Under **Fenster, Türen und Kofferraum**, select individual windows in
**Fenster (mehrere Items)** (`windowItems`) and door contacts and boot in
**Türen und Kofferraum (mehrere Items)** (`doorItems`). No extra Item group is
needed.

The collapsed view summarises selected Items, for example
**Öffnungen: alle überwachten zu**, **⚠ Öffnungen: 2 offen**, or
**2 offen · 1 unbekannt**. Unknown Items never count as closed. Empty
categories are hidden and duplicate Items count once.

Tap **Öffnungen · antippen** to open details grouped under **Fenster** and
**Türen & Kofferraum**. Each entry uses its openHAB label, or a readable
Item name as a fallback, and shows **Offen**, **Geschlossen**, or **Unbekannt**.
Unknown entries also display their raw state. Tire pressures appear in the
same panel when configured.

| Category | Open | Closed |
| --- | --- | --- |
| Windows | `OPEN`, `OPENED`, `INTERMEDIATE`, `TILTED`, `OPEN_TILT`, `PARTIALLY_OPEN` | `CLOSE`, `CLOSED` |
| Doors and boot | `TRUE`, `ON` | `FALSE`, `OFF` |

The four lists `windowOpenStates`, `windowClosedStates`, `doorOpenStates`, and
`doorClosedStates` override these defaults independently. For BMW windows
you can set `windowOpenStates: [OPEN, INTERMEDIATE]`. Case and surrounding
whitespace are ignored. Partially open and tilted windows count as open.
Open takes precedence if a value is in both lists of a category. `NULL`,
`UNDEF`, missing, and unmapped values remain unknown. If an Item is in both
categories, its window mapping takes precedence in the aggregate.

Typical BMW channels are `cabinDoorRow1DriverIsOpen`, `bodyTrunkDoorIsOpen`, and
`cabinWindowRow1DriverStatus`. Assign the `SECURED` value to lock status.
Lock status concerns the lock, so use the opening Items for closed/open details.
The older aggregate `openingsItem` is used only when both multi-select fields
are empty.

## iPhone and verification

Open MainUI in the openHAB app and use one card per row. Primary values are
23 px, other values 14–16 px, and supplemental text 12–13 px. The display uses
MainUI theme colours and supports dark mode.

Local checks cover YAML and expression logic. The opening summary and detail
panel were also checked in the MainUI widget editor. After importing, check
the appearance with your Item selection and on your iPhone.

- [YAML widgets](https://www.openhab.org/docs/configuration/yaml/widgets)
- [Default Item widgets](https://www.openhab.org/docs/tutorial/item_widgets)
- [Widget expressions](https://www.openhab.org/docs/ui/widget-expressions-variables.html)

## Compact display and remaining energy or fuel

The battery and fuel sections use 22 px Material icons (`battery_full` and
`local_gas_station`) with tooltips and accessible labels. The top-up amount is
next to the icon and the current amount and percentage stay on the right. A
section with no top-up source shows only the icon on the left. The odometer
follows the drive type beneath the vehicle name. Last receipt appears under lock
status and power stays in the charge status row.

For **Akku · 8,4 kWh nachladen**, `batteryMissingEnergyItem` takes priority
(BMW `smeEnergyDeltaFullyCharged`). Wh are converted to kWh. The next choice is
`batteryCapacityItem` in kWh or Wh together with state of charge. The last
choice is `batteryCapacityKwh` with state of charge. The estimate is usable
capacity × (100 − percentage) / 100 and excludes charging losses. For example,
40 kWh at 75% needs an estimated 10 kWh. An invalid value from the chosen source
shows `—`. To estimate kWh from a percentage, configure a capacity.

The current fuel amount comes from `fuelRemainingItem` in litres (BMW
`remainingFuel`). It appears before the percentage, for example **42,2 l ·
64 %**. If you configure `tankCapacityLiters`, the widget also shows the amount
to add, for example **Tank · 23,8 l nachtanken**. It subtracts the measured
remaining litres from capacity, or estimates from the percentage when the
remaining litres Item is unconfigured. Set capacities per vehicle. Missing or
invalid values from configured Items display `—`.

Current battery energy appears to the right before the percentage.
`batteryEnergyItem` takes priority for a direct measurement of **currently
stored energy**. For the estimate, leave it empty and set
`batteryCapacityItem` or `batteryCapacityKwh`. The estimate is capacity ×
percentage / 100, for example **36,0 kWh · 93 %** for 38.76 kWh at 93%.
Wh are converted to kWh. Without a direct energy Item or usable capacity,
only percentage is displayed. The delta Item controls only the top-up amount.

## Multiple charge states

Under **Status**, set **Zustände: lädt** (`chargingState`) and
**Zustände: lädt nicht** (`notChargingState`) using individual raw states.
Case must match the Item state.

```yaml
chargingState: [CHARGING, CHARGINGAC]
notChargingState: [NOCHARGING, FINISHED]
```

The defaults are `ON` and `OFF`. Existing single-string values still work.

## Multiple lock states

Under **Status**, set **Zustände: verriegelt** (`lockedState`) and
**Zustände: entriegelt** (`unlockedState`) to one or more individual states.
The defaults are `ON` and `OFF`. Existing single values still work.

```yaml
lockedState: [LOCKED, SECURED]
unlockedState: [UNLOCKED, UNSECURED]
```

## Demo views

The screenshots are from a separate openHAB 5.2.3 instance and use fictional
values and Item names. The temporary page and instance were removed afterward.

![Vehicle card and list widget with demo values](../docs/images/openhab-demo.jpg)

![Expanded window and door details](../docs/images/openhab-demo-details.jpg)
