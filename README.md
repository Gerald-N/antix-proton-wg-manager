# Wi-Fi & VPN Manager for antiX Linux

A lightweight, native GTK 3 desktop application for managing Wi-Fi connections and WireGuard VPNs, designed specifically for **antiX Linux** users running **IceWM** or **LXQt**.

Because antiX avoids `systemd` and standard desktop environments, finding a working VPN client for Proton VPN (or other WireGuard providers) can be frustrating. This app solves that by providing a simple graphical interface for `wg-quick` and `NetworkManager` (`nmcli`), bypassing broken Polkit agents by using a secure, scoped `sudoers` workaround.

## Features

- **VPN Management:** Connect, disconnect, and switch between multiple WireGuard profiles directly from the main window or the system tray.
- **Universal WireGuard Support:** Works with **any** standard WireGuard `.conf` profile (Proton VPN, Mullvad, IVPN, self-hosted, etc.).
- **Wi-Fi Management:** Scan, connect, and disconnect from Wi-Fi networks using `nmcli`.
- **System Tray Applet:** Runs in the background with a dynamic icon (shows a padlock when the VPN is active). Right-click for quick-connect options.
- **No systemd required:** Built specifically to run on antiX's sysvinit environment.

## Installation (Recommended)

Download the latest `.deb` package from the [Releases page](https://github.com/Gerald-N/antix-proton-wg-manager/releases).

```bash
sudo dpkg -i wifi-vpn-manager_1.0.0_all.deb
```

If you get a dependency error, run `sudo apt --fix-broken install` to automatically grab the required Python and GTK libraries.

The app will be added to your Application Menu and will automatically start in your system tray on your next login.

## Adding VPN Profiles

The app looks for profiles in the standard WireGuard directory.

1. Download your WireGuard `.conf` file from Proton VPN (or your provider).
2. Move it to the protected system folder:

```bash
sudo mv ~/Downloads/your-vpn-file.conf /etc/wireguard/
```

3. Lock down the permissions so your private key stays secure:

```bash
sudo chmod 600 /etc/wireguard/your-vpn-file.conf
```

## Installation (Development)

If you want to run the app directly from source:

### Dependencies

```bash
sudo apt update
sudo apt install python3-gi gir1.2-gtk-3.0 wireguard-tools network-manager ssh-askpass
```

### Clone and Run

```bash
git clone https://github.com/Gerald-N/antix-proton-wg-manager.git
cd antix-proton-wg-manager
python3 main.py
```

## Autostart (From Source)

If you are running from source and want the applet to start in the system tray on login:

1. Create the autostart folder if it doesn't exist:

```bash
mkdir -p ~/.config/autostart/
```

2. Create a file at `~/.config/autostart/wifi-vpn.desktop` with the following content (edit the paths to match where you cloned the repo):

```ini
[Desktop Entry]
Type=Application
Name=Wi-Fi & VPN
Exec=python3 /home/YOUR_USERNAME/Projects/wifi-vpn/main.py --minimized
Icon=nm-signal-100-secure
Terminal=false
```

## Usage

1. Open the app from your Application Menu or by clicking the system tray icon.
2. The **Wi-Fi** tab lets you scan for networks, connect to them, and disconnect.
3. The **VPN Profiles** tab lists every `.conf` file found in `/etc/wireguard/`. Click **Connect** next to any profile to activate it, or **Disconnect** to tear it down.
4. The tray icon updates automatically:
   - Empty Wi-Fi bars = disconnected.
   - Wi-Fi bars = connected to Wi-Fi (no VPN).
   - Wi-Fi bars with a padlock = VPN is active.

## Debugging

If the app fails to connect, check the log file:

```bash
cat ~/.config/wifi-vpn/wifi-vpn.log
```

*(Note: Private keys are automatically redacted from this log).*

## Security & antiX Polkit Note

- The app never stores your Wi-Fi passwords or WireGuard private keys directly.
- Wi-Fi authentication is handled entirely by NetworkManager.
- VPN configuration is handled entirely by `wg-quick`.
- **antiX Polkit Bypass:** Because antiX's Polkit agent (`lxpolkit`) often fails to attach to IceWM sessions properly, this app installs a scoped, passwordless `sudo` rule specifically for `/usr/bin/wg` and `/usr/bin/wg-quick` (located at `/etc/sudoers.d/wifi-vpn-manager`). This allows the app to connect smoothly without prompting for a password every 3 seconds, while keeping the rest of your system secure.
- Privileged operations are isolated to specific whitelisted commands in `app/backend/privilege.py`.