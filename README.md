# Groupo 0.1 — Desktop Master

First milestone: discover and control real Govee LAN bulbs, expose the same responsive browser UI to desktop and phone, and use the desktop as the temporary Master.

## Run on Windows

1. Extract the complete ZIP into a folder.
2. Enable LAN Control for each Govee bulb in Govee Home. Connect PC and bulbs to the same home LAN. Close competing Govee LAN programs if they monopolize UDP 4002.
3. Open the folder in Windows Terminal (PowerShell). Run:
   ```powershell
   py -3 groupo.py
   ```
   If Windows asks about firewall access, allow **Private networks only**. Open http://localhost:8080.
4. Select Lights. Within a few seconds, bulbs should appear. Use Scan for lights if necessary. Select an individual bulb or All bulbs, then change on/off, brightness, or colour.
5. On the phone, open the second URL printed by the terminal; it must be on the same home network. Ctrl+C stops the desktop Master.

Python 3.10+ is required. No packages, cloud service, accounts or API keys needed.

## Test without bulbs
`py -3 groupo.py --simulate` (eight virtual bulbs, no LAN traffic).
Use `--port 8081` if 8080 is occupied. If discovery chooses the wrong network adapter, use `--interface 192.168.x.x` with the **PC's actual LAN IPv4 address**. The app uses multicast scan UDP 4001, replies UDP 4002 and direct commands UDP 4003; see https://app-h5.govee.com/user-manual/wlan-guide.

## Scope

- Shared desktop/phone UI and world state; polling every 700 ms.
- Two-by-two button squares in reusable panels. Lights appear in groups of four; control and chase panels are also square.
- Brightness, colour, on/off and adjustable rainbow chase.
- Govee device discovery keyed by device ID. Displayed state is optimistic until the next Govee status response; UDP commands are not guaranteed delivery.
- No ESP32 firmware yet. Master / other controller / gyro / four-slider board roles and all non-light drivers are future work. No relays in the Christmas demo.
- This first build uses Python as a convenient desktop bridge; it is not a claim that an ESP32 can execute a browser app or this desktop Python program. Preserve the shared world control API when implementing ESP32 firmware, and render equivalent native display controls on the ESP32.
- Use only on your trusted private LAN. No login or encrypted transport; do not expose port 8080 or forward it to the Internet.
- Rainbow chase sends repeated colour commands. Start at lower speeds. Stop manually if network latency or bulb response causes lag.
