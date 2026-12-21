---
name: yealink-t34w-desk-phone
description: "MMH Yealink SIP-T34W desk phone is provisioned to Dialpad, with a planned future move to another platform"
metadata:
  type: project
---

MMH has a Yealink SIP-T34W desk phone (Wi-Fi MAC `C4:FC:22:4D:8E:11`, IP `10.0.50.202` on SSID `MyMagicHealer`, firmware `124.86.0.115`). Activated to Dialpad on 2026-08-31 via `https://prov.dialpad.com/` auto-provisioning. Erik plans to potentially move it to a different platform later, voip.ms was the candidate discussed.

**Why:** The provisioning method is platform-specific and non-obvious. Dialpad auto-provisions and never exposes SIP credentials; voip.ms is the opposite and requires typing every field by hand.

**How to apply:** Three things that cost time on the first setup and will again on a switch — the phone's web UI is HTTPS-only (port 80 returns `ERR_CONNECTION_REFUSED`, which reads like a firewall problem but is not); failed web logins trigger a lockout whose timer doubles on every retry, and the keypad path `Menu > Advanced > Auto Provision` bypasses it entirely; a factory reset wipes the saved Wi-Fi credentials and the custom admin password, so connect ethernet first or plan on keypad re-entry. See [[unifi-network-layout]] for the 10.0.50.x VLAN.
