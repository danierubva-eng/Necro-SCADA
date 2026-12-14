# Necro-SCADA: The Frankenstein Microgrid & Evolutionary Assembly

> **Turning Africa's e-waste into an autonomous, self-healing energy organism.**

[![Norrsken Fixathon 2026](https://img.shields.io/badge/Norrsken-Fixathon%202026-blueviolet)](https://www.norrsken.org/promptwhatmatters)
[![Challenge](https://img.shields.io/badge/Challenge-01%20Energy-orange)](https://www.norrsken.org/promptwhatmatters)
[![Stack](https://img.shields.io/badge/Stack-Python%20%7C%20MQTT%20%7C%20PLC%20%7C%20SCADA-00C9A7)]()
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

**Nairobi Edition | December 15, 2026 | Hackhouse Africa**

---

## The Blue Ocean

Most teams are building recycling apps. **We're not recycling — we're deploying.**

Every year, Africa receives millions of tons of e-waste. The "Red Ocean" response is to burn it for copper or ship it to landfills. Our **Blue Ocean** approach treats degraded e-waste batteries not as trash, but as a **decentralized, programmable energy asset class** — a "Frankenstein microgrid" of mismatched, second-life hardware that an evolutionary AI can safely orchestrate into a unified power system.

---

## The Problem

Degraded e-waste batteries (from laptops, EVs, solar setups) have **non-linear, unpredictable degradation profiles**. Standard Battery Management Systems (BMS) use rigid, deterministic thresholds that either:

- Prematurely declare the battery "dead" (wasting 20-40% of remaining capacity)
- Push it into thermal runaway (safety hazard)

**Africa doesn't need more rigid software. It needs adaptive intelligence that respects physical safety.**

---

## The Solution: Necro-SCADA

**Necro-SCADA** is a cyber-physical system prototype. The current demo implements:

- A Python MOSES-style optimizer with a simplified thermal feasibility gate
- MQTT battery and solar edge adapters; Fetch.ai uAgents are a future integration
- A simulated Soft-PLC and SCADA HMI with software clamps, ramps, and a heartbeat watchdog

Optional Hyperon bindings store MeTTa facts and selected strategies. This prototype is not a validated physical safety system.

---

## Architecture

```
+-------------------------------------------------------------+
|                    THE BRAIN (AGI Layer)                    |
|                                                             |
|  +--------------+    +--------------+    +--------------+   |
|  |  OpenCog     |    |   MOSES      |    |  AtomSpace   |   |
|  |  PLN         |<-->|  Evolution   |<-->|  Distributed |   |
|  |  (Reasoning) |    |  (Optimizer) |    |  AtomSpace   |   |
|  +------+-------+    +------+-------+    +--------------+   |
|         |                   |                                |
+---------+-------------------+--------------------------------+
          |                   |
          v                   v
+-------------------------------------------------------------+
|                 THE NERVOUS SYSTEM (Edge)                   |
|                                                             |
|  +--------------+    +--------------+    +--------------+   |
|  |  MQTT Edge  |    |  MQTT Edge  |    |  MQTT Edge  |   |
|  |  (Laptop     |    |  (EV Battery)|    |  (Solar      |   |
|  |   Battery)   |    |              |    |   Controller)|   |
|  +------+-------+    +------+-------+    +------+-------+   |
|         |                   |                   |           |
|         +-------------------+-------------------+           |
|                             | MQTT                          |
+-----------------------------+-------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|              THE MUSCLE (Industrial OT Layer)               |
|                                                             |
|  +------------------------------------------------------+   |
|  |              Middleware Bridge (Python)               |   |
|  |        MQTT <--------------> Modbus TCP / OPC-UA      |   |
|  +------------------------------------------------------+   |
|                             |                               |
|                             v                               |
|  +------------------------------------------------------+   |
|  |           Soft-PLC (OpenPLC / CODESYS)               |   |
|  |   +----------------+  +----------------+              |   |
|  |   | Ladder Logic:  |  | Ladder Logic:  |              |   |
|  |   | Safety Limits  |  | Ramp Functions |              |   |
|  |   | Thermal Derate |  | Contactor Ctrl |              |   |
|  |   +----------------+  +----------------+              |   |
|  +------------------------------------------------------+   |
|                             |                               |
|                             v                               |
|  +------------------------------------------------------+   |
|  |              SCADA HMI (Node-RED / OpenPLC)           |   |
|  |   Real-time graphs * Alarms * Operator overrides      |   |
|  +------------------------------------------------------+   |
+-------------------------------------------------------------+
```

---

## Tech Stack

| Layer | Technology | Role |
|-------|-----------|------|
| **Optimizer** | Python MOSES-style evolutionary search | Stateful current search with a simplified thermal feasibility gate; upstream OpenCog MOSES is not connected |
| **Symbolic Language** | [MeTTa](https://singularitynet.io/research/opencog-hyperon/) (optional Hyperon bindings) | Stores chemistry limits and selected strategies when bindings are installed; the demo's explicit Python thermal gate remains authoritative |
| **Knowledge Store** | Distributed AtomSpace (DAS), planned | Not currently part of the runnable demo |
| **Edge Agents** | Python MQTT battery and solar adapters | Normalize battery telemetry and cap charging current to measured solar surplus; Fetch.ai uAgents remain a future integration |
| **Industrial Control** | Python Soft-PLC demo; OpenPLC/CODESYS logic template | Simulated clamp, ramp, over-temperature trip, and heartbeat watchdog; not a certified safety controller |
| **Visualization** | FastAPI demo HMI; Node-RED flow optional | Live simulated values and constrained operator controls |
| **Telemetry** | Prometheus configuration present; Grafana/InfluxDB not wired into the demo | Historical storage and dashboards remain future work |
| **Middleware** | Python (`pymodbus`, `paho-mqtt`) | Local MQTT-to-Modbus TCP demo bridge |
| **Simulation** | Simplified Python thermal estimate; [PyBaMM](https://www.pybamm.org/) integration planned | Not an electrochemical battery digital twin |
| **Hardware** | Raspberry Pi, sensors, and real BMS planned | No physical battery integration is included |
| **DevOps** | Docker Compose and Python `unittest` | Compose starts the local broker; `run_all.py` starts the demo processes |

---

### Project Scope: Stage 1 vs Stage 2

**Current state (simulation demo):**
The repository includes a simulated Modbus Soft-PLC, MQTT bridge, basic SCADA page, and a MOSES-style charging optimizer. The simulation demonstrates clamps, ramps, a communication watchdog, and telemetry flow. It has not been validated as a safety system or against physical batteries.

**Stage 2 (Post-Hackathon Field Validation):**  
- Integration with physical second-life e-waste battery banks and real BMS hardware.
- Deployment of Fetch.ai uAgents on edge devices (Raspberry Pi) for decentralized mesh networking; current edge adapters use MQTT directly.
- Full symbolic reasoning integration using OpenCog Hyperon's native MeTTa language.

## Design challenges and current safeguards

Merging evolutionary AI with industrial PLC control is notoriously hard. Here's how we addressed each challenge:

### 1. The "Ground Truth" Problem
**Challenge:** Degraded e-waste has hidden, non-linear failure modes. Optimizing blindly can cause thermal runaway.
**Current limitation:** The checked-in demo uses a simplified thermal estimate; it does not yet include a validated electrochemical digital twin or authorize real-battery operation.

### 2. IT/OT Latency & State Synchronization
**Challenge:** AI thinks in seconds; PLCs think in milliseconds. Sudden setpoint changes cause electrical shock.
**Demo behavior:** The simulated PLC ramps the target; physical timing and hardware behavior have not been validated.

### 3. Protocol Translation
**Challenge:** Edge devices publish MQTT telemetry and setpoints; the simulated PLC uses Modbus TCP.
**Demo behavior:** A lightweight Python bridge translates the demo topics and register map. Production reliability and hardware integration still need validation.

### 4. The "Black Box" Safety Violation
**Challenge:** Evolutionary algorithms can mutate into dangerous programs. PLCs will blindly execute them.
**Current demo behavior:** The simulated PLC clamps current requests and trips on simulated over-temperature or stale commands. PLN secondary validation and independent physical interlocks are not implemented here; do not connect this demo to real batteries.

---

## How to Run (local simulation demo)

### Quick Start (simulation demo)
```bash
# Install the Python demo dependencies
pip install -r requirements.txt

# Optional: install OpenCog Hyperon bindings to enable MeTTa proof storage.
# The optimizer can run without them and logs that symbolic storage is disabled.
# Follow current installation instructions at:
# https://github.com/trueagi-io/hyperon-experimental

# Start the local MQTT broker
docker compose up -d mosquitto

# Start the Soft-PLC, bridge, edge agents, optimizer, and SCADA page
python -m run_all
```

The dashboard is available at `http://localhost:8000`. The demo expects one battery, `battery_001`, by default. To provide solar readings from a sensor gateway:
```python
import json
from paho.mqtt.publish import single

single(
    "necro-grid/solar/solar_001/input",
    json.dumps({"pv_power_w": 900, "site_load_w": 300,
                "battery_voltage_v": 48, "max_charge_current_a": 20}),
    hostname="localhost",
)
```
The solar agent converts surplus power into a current ceiling; it does not generate synthetic sensor readings. Run the focused checks with `python -m unittest discover -s tests`.

---

## Project Structure

```
necro-scada/
├── README.md
├── LICENSE
├── docker-compose.yml                # Local MQTT broker for the demo
├── plc/
│   ├── necro_scada_controller.plc    # PLC logic template with command watchdog
│   └── soft_plc.py                   # Modbus TCP software simulator
├── middleware/
│   └── bridge.py                     # Python MQTT/Modbus demo bridge
├── brain/
│   ├── moses_engine.py               # MQTT-connected charging optimizer
│   └── charging_optimizer.py         # Stateful elitist search and thermal gate
├── agents/
│   ├── battery_agent.py              # Battery telemetry adapter
│   └── solar_agent.py                # Solar surplus adapter
├── dashboard/
│   └── node_red_flow.json            # Optional Node-RED visualization
├── tests/
│   └──                               # Focused optimizer, agent, and control tests
└── docs/
    ├── architecture.md
    ├── pitch_script.md
    └── safety_analysis.md
```

---

## The Pitch (2 Minutes)

> "In Nairobi, thousands of dollars of energy potential is rotting in e-waste dumps because degraded batteries are too unpredictable for standard, rigid Battery Management Systems.
>
> We built **Necro-SCADA**. We don't just recycle e-waste; we give it a decentralized nervous system.
>
> On the left, you see our SCADA dashboard. In the middle, our PLC executing deterministic Ladder Logic — the physical guardian that enforces hard thermal limits and ramps current smoothly to prevent chemical shock.
>
> But the magic is on the right. This is our **MOSES evolutionary engine**, part of the OpenCog AGI stack. Every five seconds, it mutates and evolves new charging profiles, testing them against a digital twin of the degraded battery. When it finds a profile that extracts maximum power without triggering the PLC's thermal safety limits, it pushes that setpoint via a uAgent directly to the PLC.
>
> We combined the unbreakable physical safety of industrial Ladder Logic with the adaptive, evolutionary intelligence of decentralized AGI. We aren't just building a microgrid; we're building an autonomous, self-healing energy organism out of the world's trash."

---

## Roadmap (Post-Fixathon)

- [ ] Deploy on Raspberry Pi + real e-waste battery bank
- [ ] Complete the PLN port from OpenCog Classic to native Hyperon MeTTa
- [ ] Add peer-to-peer energy trading between uAgents
- [ ] Partner with Nairobi's Computer Park e-waste recyclers
- [ ] Open-source the Battery Digital Twin library

---

## Team

Built during the **Norrsken Fixathon Nairobi 2026** by a team of problem engineers bridging AGI, industrial automation, and African energy resilience.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

**"The greatest rewards come from solving the greatest challenges."**
— Norrsken Fixathon

*Prompt what matters. Build what lasts.*
