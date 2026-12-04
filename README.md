# Dobiss for Home Assistant

A custom [Home Assistant](https://www.home-assistant.io/) integration for **Dobiss AmbiancePRO** and **EvolutionPRO** lighting systems.

It connects straight to the Dobiss controller over your local network, so you don't need MQTT, Docker or an external bridge. Modules and outputs are found automatically, and every output shows up in Home Assistant as a light.

> This integration is a Python port of [DobissConnector](https://github.com/VandenboschVincent/DobissConnector) by [@VandenboschVincent](https://github.com/VandenboschVincent). The original is a .NET bridge between Dobiss and MQTT. Thanks to him for working out the protocol.

---

## ✨ Features

- 🔍 **Finds everything automatically:** modules, output names and types are read from the controller
- 🖱️ **Set up in the UI:** no YAML needed
- 💡 **Lights:**
  - Relay outputs: on/off
  - Dimmer outputs: on/off and brightness
  - 0–10 V outputs: on/off
- 🧩 **One device per Dobiss module**, so your entities stay organised
- 🔄 **Status checks on a timer** pick up changes made with wall switches (every 5 seconds by default, adjustable)
- ⚡ **The UI updates immediately** when you switch a light from Home Assistant
- 🙈 **Unnamed outputs are disabled** by default, so unused channels don't clutter your setup
- 🏠 **Runs entirely on your local network**, with no cloud

---

## ✅ Requirements

| Requirement | Details |
| --- | --- |
| Dobiss system | AmbiancePRO or EvolutionPRO with a network connection |
| Home Assistant | 2024.12 or newer |
| Network | Home Assistant can reach the controller on TCP port `10001` |

> [!IMPORTANT]
> The Dobiss controller only accepts **one connection at a time**. Stop anything else that talks to it before installing, such as the original DobissConnector container, another integration, or software that polls it continuously. Otherwise you'll get timeouts and lights showing as unavailable.

---

## 📦 Installation

### HACS (recommended)

1. Open **HACS** in Home Assistant.
2. Click the **⋮** menu (top right) → **Custom repositories**.
3. Add `https://github.com/YOUR_USERNAME/YOUR_REPO` with category **Integration**.
4. Search for **Dobiss** and click **Download**.
5. **Restart** Home Assistant.

---

## ⚙️ Configuration

1. Go to **Settings → Devices & Services**.
2. Click **+ Add Integration** and search for **Dobiss**.
3. Enter:

   | Field | Description | Default |
   | --- | --- | --- |
   | **Host** | IP address of your Dobiss controller | — |
   | **Port** | TCP port of the controller | `10001` |

4. Click **Submit**. The integration connects to the controller, finds your modules and creates the entities.

### Options

After setup, click **Configure** on the integration card to change:

| Option | Description | Default | Range |
| --- | --- | --- | --- |
| **Polling interval** | How often (in seconds) light status is read from the controller | `5` | 1–300 |

A shorter interval picks up wall-switch changes faster, but puts more load on the controller.

---

## 💡 Entities

Each output on each module becomes a `light` entity:

| Module type | Supported features |
| --- | --- |
| `RELAY` (12 outputs) | On / Off |
| `DIMMER` (4 outputs) | On / Off, Brightness |
| `ZERO_TO_TEN_VOLT` (4 outputs) | On / Off |

- **Names** come from the names programmed in your Dobiss installation.
- **Outputs without a name** are created as `Output N`, but **disabled**. To use one, go to **Settings → Entities**, find it and enable it.
- **Devices** are named `Dobiss module <number> (<type>)`.

### Example automation

```yaml
automation:
  - alias: "Kitchen light on at sunset"
    trigger:
      - platform: sun
        event: sunset
    action:
      - service: light.turn_on
        target:
          entity_id: light.kitchen
        data:
          brightness_pct: 60
```

---

## 🛠️ Troubleshooting

### "Could not connect to the Dobiss controller"
- Check the IP address and port (`10001`).
- Make sure Home Assistant and the controller are on the same network, or can reach each other.
- Make sure **nothing else is connected** to the controller (see the note under Requirements).
- Test the connection from the Home Assistant terminal:
  ```bash
  nc -zv <dobiss-ip> 10001
  ```

### "Connected, but no modules were found"
The controller answered but reported no modules. Check that your installation is an AmbiancePRO or EvolutionPRO system. Other Dobiss systems use a different protocol.

### Lights keep becoming unavailable
- Another client may be using the controller connection.
- Try a longer polling interval, such as 10–15 seconds.

### Debug logging

Add this to `configuration.yaml` and restart:

```yaml
logger:
  default: warning
  logs:
    custom_components.dobiss: debug
```

Then check **Settings → System → Logs**. Please include these logs when you open an issue.

---

## ⚠️ Known limitations

- **0–10 V outputs are on/off only.** This matches the original DobissConnector. If yours should dim, change the `dimmable` property in `api.py` to:
  ```python
  return self.module_type in (ModuleType.DIMMER, ModuleType.ZERO_TO_TEN_VOLT)
  ```
- **Status is checked on a timer.** The controller doesn't announce changes, so wall-switch changes appear after up to one polling interval.
- **No moods or groups yet.** The protocol supports them, and they could become scene or button entities later.
- **New modules aren't picked up automatically.** If you add or rename modules or outputs in Dobiss, reload the integration (**⋮ → Reload**).

---

## 🔬 How it works

The integration talks to the controller over a TCP protocol on port `10001`. The controller first echoes each request back, padded to 32 bytes, and then sends its reply, also padded to 32 bytes.

| Action | Request (hex) | Reply |
| --- | --- | --- |
| List modules | `AF0B00003000100110FFFFFFFFFFFFFFAF` | 16 bytes, one bit per module address |
| Module info | `AF10FF<mod>0000100110FFFFFFFFFFFFAF` | 16 bytes (address, type at byte 14) |
| Output names | `AF10<type><mod>0100200<n>20FFFFFFFFFFFFAF` | 32 bytes per output (30 bytes name, type, group) |
| Status | `AF01<type><mod>0000000100FFFFFFFFFFFFAF` | 16 bytes, one value per output |
| Set output | `AF02FF<mod>0000080108FFFFFFFFFFFFAF` + 8-byte action | — |

`api.py` has no Home Assistant dependencies, so you can use it in other Python projects too.

---

## 🤝 Contributing

Issues and pull requests are welcome! It helps a lot if you include:
- Your Dobiss system type (AmbiancePRO or EvolutionPRO) and your modules
- Your Home Assistant version
- Debug logs (see [Troubleshooting](#debug-logging))

---

## 🙏 Credits

- [DobissConnector](https://github.com/VandenboschVincent/HomeAssistantDobissConnector) by [@VandenboschVincent](https://github.com/VandenboschVincent), which this integration's protocol code is ported from.

---

## 📄 License

[MIT](LICENSE)

This project is not affiliated with or endorsed by Dobiss.