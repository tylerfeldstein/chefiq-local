# The protocol

What Chef iQ thermometers and the base station say over Bluetooth, as far as it's known, and what nobody has worked out yet. If
you have a device that says something else, [your diagnostics file helps](#how-to-help).

Where the knowledge comes from:

- The packets of the thermometers are described and read by [chefiq-ble](https://github.com/Invader444/chefiq-ble), which builds
  on [ble_monitor](https://github.com/custom-components/ble_monitor). Its author checked protocol 5 on a CQ60, and I did on two
  more. Nobody has checked the older ones on a device.
- The reports of the base station were worked out for this project on one iQ Sense with firmware 4.2.3 and two thermometers with
  firmware 3.2.1, by comparing them with the broadcasts of the same second.

All numbers have their low byte first. Bytes are counted from 0, and `[2:4]` means bytes 2 and 3.

## Broadcasts of a thermometer

They are advertisements that can't be connected to, with manufacturer data for the company 1485 (`0x05CD`) and the local name
`CQ60`. There are up to 18 bytes after the company, and about one packet arrives each second.

The first two bytes say what it is:

| Where | What |
|---|---|
| Low half of byte 0 | The kind: 0 name, 1 temperatures, 3 status |
| High half of byte 1 | The protocol, major version |
| Low half of byte 1 | Minor version |
| High half of byte 0 | Patch version |

So `01 50` begins the temperatures of protocol 5.0.0.

A temperature is a signed 16-bit number in tenths of a degree Celsius. 32000 and above means "no reading", and `0x7FFF` has been
seen. A value outside of -40 to 600 °C isn't one of a thermometer.

### Protocol 5

Temperatures (kind 1):

| Bytes | What |
|---|---|
| `[2:4]` | Air |
| `[4:6]` | Food, as the thermometer itself sees it |
| `[6:8]` | Sensor 1, at the tip |
| `[8:10]` | Sensor 2 |
| `[10:12]` | Sensor 3 |
| `[12:14]` | Sensor 4 |
| `[14:16]` | Unknown. In the packets I've seen it repeats the air. |
| The last two | Unknown, perhaps a checksum |

Status (kind 3):

| Bytes | What |
|---|---|
| `[2:8]` | Its own Bluetooth address |
| `[8]` | Battery in percent |
| `[9]` | Temperature of its electronics in whole °C |
| `[10:15]` | Unknown. Two examples from byte 8 on: `64 20 1e 01 03 01 00` and `64 18 16 11 03 00 00` |
| The last two | Unknown, perhaps a checksum |

Name (kind 0): `[2:14]` is text such as `Probe 1`, filled up with zeros. The number in it is the one that's printed on the
thermometer.

### Protocol 4

Not checked on a device.

| Kind | Bytes | What |
|---|---|---|
| Temperatures | `[2]` | Battery in percent |
| | `[3]` | Electronics in °C |
| | `[4:6]` | Air |
| | `[6:8]` | Food |
| | `[8:10]`, `[10:12]`, `[12:14]` | Sensors 1 to 3 |
| | `[14:16]` | Unknown |
| Status | `[2:8]` | Its own address, and nothing else that's known |

### Protocols 2 and 3

Not checked on a device. They have no status, and one sensor in the food.

| Bytes | What |
|---|---|
| `[2:8]` | Its own address |
| `[8]` | Battery in percent, only in protocol 3 |
| `[9]` | Electronics in °C |
| `[10:12]` | Food |
| `[12:14]` | Air |
| `[14:16]` | Unknown |

### How a thermometer is told from something else

The company number isn't enough, because some devices put a measurement in its place. A packet counts only if its major version
is 2 to 5 and everything that its kind should have is there and plausible. Where it carries its own address, that has to be the
address of the sender.

## The base station

### Its broadcast

It uses the same company number, but its data has 20 bytes, its name is `iQ Sense` with a number, and it can be connected to.
The last byte is the only one that changed while I watched:

| Last byte | What |
|---|---|
| `05` | Closed. It hangs up on strangers right after the connection. |
| `01` | Open for pairing, for about a minute after two presses of the power button |

While somebody is connected it doesn't broadcast at all, so nobody else can find it.

### Pairing

In the open state it asks for a bond with "Just Works", which means without a number to compare. Afterwards that device may
connect at any time, also in the closed state.

### It switches itself off

On the one that was measured, this happened 1213 seconds after the last connection was made, although the connection still stood
and reports came. A new connection begins the time again, so the integration makes one every 15 minutes while a thermometer is
out of its dock. With that it was still on 22 minutes after a connection, when the measurement ended. The characteristic `9c6fffc2-…` reads 1200, which fits. Nobody has tried to write to it, and the integration
doesn't.

### What it offers

| Service | What |
|---|---|
| `048a00ff-cd06-4d57-a048-ccd5cb9f8f43` | The thermometers. This is the only one that the integration uses. |
| `9c6f00fc-0420-41c1-bd98-7a015c45dc5a` | Seems to be settings. Not worked out. |
| `8a7100fe-…`, `6ac400fb-…`, `f64000fd-…` | Wi-Fi, account and commands. They hold names of networks and identifiers, so the integration never reads them, and please don't put their content into an issue. |
| `180a` | Device information |

In the first service there are two characteristics:

| Characteristic | What |
|---|---|
| `048af000-cd06-4d57-a048-ccd5cb9f8f43` | Notifies. One report for each thermometer, about every 3 seconds, and every 30 while it's in the dock. Subscribing is enough. |
| `048af010-cd06-4d57-a048-ccd5cb9f8f43` | Read and notify. The list of its thermometers: one report after the other. |

### A report

A report is a row of entries. Each has a tag (2 bytes), a type (1 byte), the length of the value (1 byte), and the value.

| Type | Value |
|---|---|
| `00` | Yes or no, 1 or 0 |
| `01`, `02`, `04` | Whole number |
| `06` | Time in Unix seconds |
| `09` | Floating point number with 32 bits |
| `0b` | Text |
| `0d` | Bluetooth address, in the order in which it's read |

These tags are known. Temperatures here are in °F, unlike in the broadcasts.

| Tag | What |
|---|---|
| `0x0010` | Address of the thermometer |
| `0x0000` | Time of the reading, by the clock of the base station |
| `0x0019` | The printed number. It can be 0 while the thermometer is out of its dock. |
| `0x0017` | Its name |
| `0x0018` | Has been 1 in every report. The integration takes it to mean that the base station hears the thermometer itself. |
| `0x0020` | 1 out of the dock, 0 in the dock |
| `0x0021` | Signal at the base station, a signed byte in dBm |
| `0x0022` | Battery in percent |
| `0x0023` | Electronics |
| `0x0024` | Food, as the thermometer itself sees it |
| `0x0025` | Air |
| `0x0028` to `0x002b` | Sensors 1 to 4 |
| `0x002c` | The air once more |
| `0x0014`, `0x0013` | Firmware and hardware of the thermometer |
| `0x0015` | Serial number. Private: it's skipped and never written anywhere. |

In the dock the temperatures are those of a thermometer that is charging, so they are ignored.

### What it doesn't offer

All its network ports are closed. Over Wi-Fi it only speaks with the maker's cloud, so there's no way to ask it there.

## What nobody has worked out

- The status of protocol 5 from byte 10 on, and the last two bytes of every packet
- The tags `0x0011`, `0x0012`, `0x0016`, `0x001b`, `0x001c`, `0x001d`, `0x0026` and `0x0027` of the base station
- The first 19 bytes of the base station's broadcast
- The service `9c6f00fc-…`
- Everything about protocols 2 to 4 on a real device

## How to help

[Open an issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose) with the form for a thermometer that isn't
understood, and attach the diagnostics (**Settings > Devices & services > Chef iQ (local)**, the menu with three dots next to
**Cook**, **Download diagnostics**). Under `packets` it has the last 40 status packets that differ, the last 40 with
temperatures, how many of each kind came, and those that weren't understood. The address in them is replaced by zeros. For a
base station it lists the tags that aren't known, without their values.

It helps most if something changes while you watch, and you write down what the Chef iQ app shows at that moment: the battery
before and after charging, or one sensor in ice water and the others not.
