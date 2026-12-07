# Vela (a Fedora Remix)

A clean Fedora 45 desktop with GNOME, gaming apps and a local assistant.

**Status: the code is tested in parts. The image and ISO have never been built or booted.**

## Get the ISO

1. Make a free GitHub account and a new **public** repository.
2. Upload everything in this folder, keeping the folder layout. The `.github`
   folder is hidden on some computers; check it uploaded. If not, use
   "Add file > Create new file", name it `.github/workflows/build.yml`, and paste it in.
3. Open the **Actions** tab, choose **Build Vela ISO**, press **Run workflow**.
4. When it turns green, download `vela-45-x86_64-iso` from the run page and unzip it.
5. If it turns red, copy the error from the failed step and send it back for a fix.
6. For updates to reach an installed PC: GitHub profile > Packages > vela >
   Package settings > change visibility to Public.

Or on a Linux PC with podman: `sudo bash build-iso.sh` (updates won't work this way).

## Install

Test in a virtual machine first. Installing can erase a disk.

1. Write the ISO to a USB stick (Fedora Media Writer).
2. Boot it, pick language and disk. Tick encryption if you want it.
3. Reboot. Create your name and password.
4. Stay online while the apps download (several GB). `vela-apps status` shows progress.

## What you get

- Steam, Firefox, LibreOffice, Heroic, Lutris, Bottles, Prism Launcher, Discord, OBS
- Proton-GE and ProtonUp-Qt (Steam downloads Valve's Proton versions itself)
- Equalizer: open **Easy Effects**, then Effects > Add effect > Equalizer
- Wi-Fi, Bluetooth, printing, firmware updates
- Firewall on, remote login (SSH) off
- **M!dn?ght**: open it and press "Download model" (2.7 GB, once). Terminal: `midnight`
- **Nightwatch**: `nightwatch "my sound stopped"` suggests fixes and asks before each

## What M!dn?ght can do

It reads, writes, moves and trashes files in your home folder and changes desktop
settings, with undo. It asks first for hidden or auto-running files, security
settings, app installs and admin actions. It cannot read passwords or SSH keys,
and has no free-form terminal. A small model can be fooled by text inside a file,
which is why those limits exist.

## Known limits

- NVIDIA's proprietary driver is not included (open-source driver only).
- Some online games block Linux through anti-cheat.
- Size, RAM and boot-time targets are unmeasured.
- Updates download in the background and apply at your next reboot.
- "Vela" is used by other projects, and the Fedora branding rules have not been
  fully applied. Keep it personal; don't publish it as a distro yet.

Vela is not provided or supported by the Fedora Project.
