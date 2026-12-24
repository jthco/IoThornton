# Groupo 0.5 — Desktop Master, sliders & gyro inputs

First milestone: discover and control real Govee LAN bulbs, expose the same responsive browser UI to desktop and phone, and use the desktop as the temporary Master.

## Run on Windows

1. Extract the complete ZIP into a folder.
2. Enable LAN Control for each Govee bulb in Govee Home. Connect PC and bulbs to the same home LAN. Close competing Govee LAN programs if they monopolize UDP 4002.
3. Open the folder in Windows Terminal (PowerShell). Run:
   ```powershell
   py -3 groupo.py
   ```
   If Windows asks about firewall access, allow **Private networks only**. Open http://localhost:8081.
4. Select Lights. Within a few seconds, bulbs should appear. Use Scan for lights if necessary. Select an individual bulb or All bulbs, then change on/off, brightness, or colour.
5. On the phone, open the second URL printed by the terminal; it must be on the same home network. Ctrl+C stops the desktop Master.

Python 3.10+ is required. No packages, cloud service, accounts or API keys needed.

## Test without bulbs
`py -3 groupo.py --simulate` (eight virtual bulbs, no LAN traffic).
The default port is now 8081, since your desktop already has a service on 8080. Use `--port 8082` if necessary. If discovery chooses the wrong network adapter, use `--interface 192.168.x.x` with the **PC's actual LAN IPv4 address**. The app uses multicast scan UDP 4001, replies UDP 4002 and direct commands UDP 4003; see https://app-h5.govee.com/user-manual/wlan-guide.

## Scope

- Shared desktop/phone UI and world state; polling every 700 ms.
- Two-by-two button squares in reusable panels. Lights appear in groups of four; control and chase panels are also square.
- Brightness, colour, on/off and adjustable rainbow chase.
- Govee device discovery keyed by device ID. Displayed state is optimistic until the next Govee status response; UDP commands are not guaranteed delivery.
- No ESP32 firmware yet. Browser-based Master interface, other controller, four-slider sensor, and gyro-angle input roles work; physical phone orientation requires browser support and HTTPS. Non-light hardware drivers are future work. No relays in the Christmas demo.
- This first build uses Python as a convenient desktop bridge; it is not a claim that an ESP32 can execute a browser app or this desktop Python program. Preserve the shared world control API when implementing ESP32 firmware, and render equivalent native display controls on the ESP32.
- Use only on your trusted private LAN. No login or encrypted transport; do not expose port 8081 or forward it to the Internet.
- Rainbow chase sends repeated colour commands. Start at lower speeds. Stop manually if network latency or bulb response causes lag.

## Four-slider sensor demo
1. Start the desktop Master and verify Lights.
2. Open the printed LAN URL on a phone. In Settings, choose **Four-slider sensor**. The phone becomes a network sensor publishing four independent values, 0–100.
3. On the desktop, open **Inputs**. You can see all four values and assign any slider to All lights brightness or Rainbow chase speed. Assignments default to Unassigned.
4. Start the rainbow chase in Lights, then move its assigned speed slider on the phone. Moving the slider updates the shared World; it doesn't itself start the chase.
5. Choose Other controller in Settings to use the phone as a normal controller again.

Each browser gets a persistent node ID and client role. Actual authority remains with the desktop server. Node values and assignments are in RAM for this prototype and are lost when the server stops. ESP32 deployment is not implemented.

## Gyro sensor
Choose **Gyro sensor** in Settings. It publishes three separate orientation angles:
- Alpha: 0 to 360 degrees (rotation about Z).
- Beta: -180 to 180 degrees (front-to-back rotation about X).
- Gamma: -90 to 90 degrees (side-to-side rotation about Y).

The local HTTP app supports manual angles for demonstration. On a supported secure-context browser, tap Use phone motion to opt in to the phone's actual orientation events. All three angles are published together; actual availability depends on device/browser permissions and sensors. This is orientation, not raw gyro angular velocity. The Inputs page displays the angles and allows independent bindings to brightness or chase speed, normalized over each angle's range. Bindings are optional, and avoid assigning multiple moving inputs to the same destination.

## GitHub Pages
Publish main branch / (root) in repository Settings > Pages. The root index.html is both the local app and the hosted client. GitHub Pages itself does not run the Master or the Govee UDP protocol.
- On the PC, run `py -3 groupo.py --allow-pages` (optionally `--simulate`).
- Visit the HTTPS project page from a supported current browser on the same house LAN.
- Enter the private IPv4 URL and per-run pairing token printed by the Master. Approve the browser's local-network permission if prompted.
- Use Settings > Gyro sensor > Use phone motion on the phone.
- A cross-origin connection requires browser Local Network Access support. Current Chrome supports HTTP private-IP access from HTTPS with a permission grant; other browsers may block it. If it fails, open the normal local HTTP URL and use manual angles.
- The Master accepts cross-origin API access only from https://jthco.github.io, only when `--allow-pages` is explicitly supplied, and only with the per-run token. Keep this token private. Direct LAN HTTP remains unencrypted and intended only for trusted networks. Never port-forward the Master. The token stays in the hosted page's memory, not in the URL or permanent browser storage.
- The GitHub origin is shared by projects under jthco.github.io; trust the hosted code and never share the token. No cloud relay or cloud bulb control is used.

## Versions and discovery
The header shows the UI version, and the status line shows both the UI and Master versions. They can differ temporarily when GitHub Pages updates before the local Master. Settings also reports whether Pages access is enabled (with v0.4 Master or later). The v0.4 UI remains compatible with v0.3 Master.

Any controller can request discovery through Lights > Scan for lights or Settings > Discover lights. The desktop remains the Master; there is no need to change roles. The Master rescans every 30 seconds.

## Groupo 0.5
- The Master remembers discovered Govee device IDs and stable bulb numbers in `~/.groupo/bulbs.json` (the Windows user's home folder). This private local file is not uploaded and survives replacing the application directory. Override with `--registry PATH` if needed. Live IP addresses and light state are rediscovered; the first run of 0.5 establishes the numbering.
- On Lights, select a bulb with the upper part of its tile and toggle it independently with the ON/OFF button below. The hue slider sends live colour commands while dragging, coalesced to avoid excessive traffic.
- Custom replaces the reserved Sensors page. Run Police Lights alternates red and blue across odd and even numbered bulbs, alternating four-second fast and slow sections. Stop leaves the last colour. Rainbow chase and police lights are mutually exclusive; manual colour changes or switching any bulb off stop the effect. Avoid flashing effects when anyone present is sensitive to them.
- In-app Back and the phone/browser Back button return to the previous page rather than leaving Groupo from a subpage.
- Pages UI 0.5 can still control lights via Master 0.4, but Police Lights requires Master 0.5.
