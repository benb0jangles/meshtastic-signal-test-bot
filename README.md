# Meshtastic Signal Test Bot

A Python bot for measuring signal strength (SNR/RSSI) and latency between Meshtastic nodes.

## Features

- **Signal Strength Measurement**: Captures SNR (Signal-to-Noise Ratio) and RSSI (Received Signal Strength Indicator)
- **Latency Calculation**: Measures time between message sent and message received
- **Bidirectional Testing**: Can send AND receive simultaneously for full duplex testing
- **Automatic Replies**: Responder mode automatically sends signal reports back to sender
- **Detailed Logging**: All measurements logged to both console and file

## How It Works

1. **SENDER mode**: Periodically sends test messages containing timestamp
2. **RESPONDER mode**:
   - Receives test messages
   - Extracts signal strength (SNR/RSSI) from packet metadata
   - Calculates latency from embedded timestamp
   - Sends reply containing all measurements
3. **BOTH mode**: Acts as both sender and responder for bidirectional testing

## Measured Data

### From Packet Metadata
- **SNR (Signal-to-Noise Ratio)**: Quality of signal above noise floor (in dB)
  - Higher is better
  - Typical range: -20 dB (poor) to +10 dB (excellent)
  - Below -15 dB: Unreliable connection
  - Above 0 dB: Strong connection

- **RSSI (Received Signal Strength Indicator)**: Raw signal strength (in dBm)
  - Higher (less negative) is better
  - Typical range: -120 dBm (weak) to -30 dBm (strong)
  - Below -110 dBm: Very weak, unstable
  - Above -80 dBm: Strong signal

- **Hop Limit**: Remaining mesh hops (helps identify mesh routing)

### Calculated Data
- **Latency**: Time from message send to message receive (in milliseconds)

## Installation

### Prerequisites

```bash
# Install Python 3.7 or higher
python3 --version

# Install Meshtastic Python library
pip install meshtastic
```

### Setup

```bash
# Navigate to the bot directory
cd /mnt/c/Users/Home/Desktop/Meshtastic/meshtastic-signal-test-bot

# Make executable (Linux/Mac)
chmod +x signal_test_bot.py
```

## Usage

### Quick Start

Run the bot interactively:

```bash
python3 signal_test_bot.py
```

You'll be prompted to select:
1. **Bot Mode**: SENDER, RESPONDER, or BOTH
2. **Connection Type**: USB/Serial, WiFi/TCP, or Bluetooth
3. **Send Interval**: How often to send test messages (sender mode)
4. **Target Node**: Specific node ID or broadcast to all

### Typical Deployment Scenarios

#### Scenario 1: Test Range Between Two Nodes

**Node 1 (Sender - your PC):**
```bash
python3 signal_test_bot.py
# Select: SENDER mode
# Select: USB/Serial (e.g., COM3)
# Interval: 30 seconds
# Target: Broadcast (leave blank)
```

**Node 2 (Responder - remote location):**
```bash
python3 signal_test_bot.py
# Select: RESPONDER mode
# Select: USB/Serial (e.g., COM4)
```

**Result**: Node 1 sends test every 30s. Node 2 measures signal and replies with SNR/RSSI/latency data.

---

#### Scenario 2: Bidirectional Testing (Both Nodes Active)

**Both Nodes:**
```bash
python3 signal_test_bot.py
# Select: BOTH mode
# Select: USB/Serial
# Interval: 60 seconds
# Target: Broadcast
```

**Result**: Both nodes send tests AND respond to received tests, giving you signal quality in both directions.

---

#### Scenario 3: Monitor Specific Remote Node

**Your PC:**
```bash
python3 signal_test_bot.py
# Select: SENDER mode
# Select: WiFi/TCP (e.g., 192.168.1.100)
# Interval: 30 seconds
# Target: 1a2b3c4d (specific node hex ID)
```

**Result**: Sends targeted tests to specific node, reduces mesh network traffic.

---

### Advanced Usage

#### Connect via WiFi (ESP32-S3 nodes only)

```bash
python3 signal_test_bot.py
# Select mode: RESPONDER
# Select connection: WiFi/TCP
# Enter IP: 192.168.1.100
```

Make sure your node has WiFi enabled (see CLAUDE.md for WiFi setup).

#### Connect via Bluetooth

```bash
python3 signal_test_bot.py
# Select mode: BOTH
# Select connection: Bluetooth
# MAC address: (leave blank for auto-discovery)
```

#### Aggressive Testing (Fast Intervals)

For close-range testing or debugging:
```bash
# Warning: May cause network congestion!
python3 signal_test_bot.py
# Interval: 5 seconds (minimum recommended)
```

## Output Examples

### Sender Output

```
📤 Broadcast test #5
```

### Responder Output (Test Received)

```
======================================================================
📨 TEST MESSAGE RECEIVED (#5)
   From: Node Alpha
   SNR: 8.5 dB
   RSSI: -67 dBm
   Latency: 1250 ms
   Hops Remaining: 3
======================================================================
✅ Sent reply to Node Alpha
```

### Sender Output (Reply Received)

```
======================================================================
📬 REPLY RECEIVED for Test #5
   From: Node Beta
   Remote measured SNR: 8.5 dB
   Remote measured RSSI: -67 dBm
   Remote measured Latency: 1250 ms
   Remote measured Hops: 3
   Our RX SNR (this reply): 7.2 dB
   Our RX RSSI (this reply): -72 dBm
======================================================================
```

## Understanding Signal Metrics

### SNR (Signal-to-Noise Ratio)

The SNR is the **most important** metric for LoRa reliability:

| SNR (dB) | Quality | Expected Behavior |
|----------|---------|-------------------|
| > 5      | Excellent | Reliable, fast communication |
| 0 to 5   | Good | Reliable with occasional retries |
| -5 to 0  | Fair | Works but slower, more retries |
| -10 to -5| Poor | Unstable, frequent packet loss |
| < -10    | Very Poor | May not connect reliably |

### RSSI (Received Signal Strength)

Raw signal strength in dBm:

| RSSI (dBm) | Quality | Range Estimate (LONG_FAST) |
|------------|---------|----------------------------|
| > -70      | Excellent | Close range (< 1 km) |
| -70 to -90 | Good | Medium range (1-5 km) |
| -90 to -110| Fair | Long range (5-15 km) |
| -110 to -120| Poor | Very long range (15-30+ km) |
| < -120     | Very Poor | At limit of range |

**Note**: Range estimates are for LONG_FAST preset in clear line-of-sight. Urban/indoor ranges are much shorter.

### Latency

Network round-trip time:

| Latency | Description |
|---------|-------------|
| < 500 ms | Direct communication (same node or 1 hop) |
| 500 ms - 2 s | Normal mesh routing (2-3 hops) |
| 2 s - 5 s | Long mesh routing (4+ hops) |
| > 5 s | Network congestion or packet retries |

## Logs

All measurements are saved to timestamped log files:

```
logs/signal_test_YYYYMMDD_HHMMSS.log
```

Example log file content:
```
2025-11-28 14:30:15 [INFO] Signal Test Bot initialized
2025-11-28 14:30:15 [INFO] Mode: sender
2025-11-28 14:30:18 [INFO] Connected! My Node ID: 1a2b3c4d
2025-11-28 14:30:18 [INFO] 📤 Broadcast test #1
2025-11-28 14:30:45 [INFO] 📬 REPLY RECEIVED for Test #1
2025-11-28 14:30:45 [INFO]    Remote measured SNR: 8.5 dB
...
```

## Tips for Effective Testing

### 1. Start Close, Move Far
- Begin with nodes 1-2 meters apart to verify setup
- Gradually increase distance
- Document SNR/RSSI at each position

### 2. Test Different Environments
- Line-of-sight (open field)
- Through buildings (urban)
- Through vegetation (woods)
- Different elevations

### 3. Optimize Based on Results
- SNR < -5 dB? → Increase TX power or adjust modem preset
- High latency? → Check hop limit, reduce mesh traffic
- Asymmetric signal? → One node may have antenna/power issue

### 4. Use BOTH Mode for Asymmetric Links
- Signal quality can differ in each direction
- Trees, buildings may block one direction more than other
- BOTH mode reveals these asymmetries

### 5. Record Environmental Conditions
- Weather (rain/fog affects 868 MHz)
- Time of day (traffic patterns)
- Antenna orientation (vertical is critical)

## Troubleshooting

### No Replies Received

**Possible causes:**
1. Responder node not running in RESPONDER or BOTH mode
2. Nodes on different regions (check `lora.region` - must be EU_868 in UK)
3. Nodes on different channels (verify channel settings)
4. Out of range (SNR too low)

**Solutions:**
```bash
# Verify both nodes have same region
meshtastic --port COM3 --get lora.region

# Check nodes can see each other
meshtastic --port COM3 --nodes

# Try broadcast mode instead of targeted
```

### High Latency (> 5 seconds)

**Possible causes:**
1. Network congestion (too many nodes transmitting)
2. Too many mesh hops
3. Retransmissions due to poor signal

**Solutions:**
```bash
# Check hop count in logs
# Reduce send interval (less traffic)
# Switch to LONG_SLOW preset for better range
meshtastic --port COM3 --set lora.modem_preset LONG_SLOW
```

### Inconsistent SNR/RSSI

**Possible causes:**
1. Moving antenna or node
2. Intermittent interference (WiFi, microwave, etc.)
3. Fading (multipath interference)

**Solutions:**
- Use longer test intervals (60+ seconds)
- Average multiple measurements
- Test at different times of day
- Ensure antennas are stable and vertical

## Integration with Other Tools

### Export to CSV

Want to analyze data in spreadsheet? Parse the log file:

```bash
# Extract SNR/RSSI measurements
grep "SNR:" logs/signal_test_*.log > signal_data.txt
```

### Automated Testing

Run headless for long-duration tests:

```python
from signal_test_bot import SignalTestBot

bot = SignalTestBot(mode='both', interval=120)
bot.connect('serial', 'COM3')
bot.start()
```

### Range Test Correlation

Run alongside Meshtastic's built-in range test:

```bash
# On sender node
meshtastic --port COM3 --set range_test.enabled true
meshtastic --port COM3 --set range_test.sender 60

# Run signal_test_bot simultaneously
python3 signal_test_bot.py
```

## Message Format (Technical Details)

### TEST Message (JSON)
```json
{
  "type": "TEST",
  "timestamp": 1732800000,
  "test_num": 5
}
```

### REPLY Message (JSON)
```json
{
  "type": "REPLY",
  "timestamp": 1732800001,
  "original_test": 5,
  "snr": 8.5,
  "rssi": -67,
  "latency_ms": 1250,
  "hops_remaining": 3
}
```

## Performance Considerations

### Network Traffic

Each test cycle generates:
- 1x TEST message (~80 bytes)
- 1x REPLY message (~150 bytes)

At 60-second intervals:
- ~230 bytes/minute
- ~13.8 KB/hour
- Very low impact on network

### Battery Impact (Mobile Nodes)

Continuous operation:
- **RESPONDER mode**: Minimal impact (only receiving)
- **SENDER mode**: Moderate impact (periodic TX)
- **BOTH mode**: Higher impact (TX + RX)

For battery-powered testing, use RESPONDER mode or increase interval to 300+ seconds.

## License

This bot is provided as-is for testing Meshtastic mesh networks. Use responsibly and comply with local radio regulations.

## Related Documentation

- [Main Project Guide](../CLAUDE.md)
- [ESP32-S3 Setup](../MESHTASTIC_SETUP_GUIDE.md)
- [Antenna Building](../DIY_GROUND_PLANE_ANTENNA_BUILD.md)
- [Meshtastic Official Docs](https://meshtastic.org/docs/)

## Support

For issues or questions:
1. Check logs in `logs/` directory
2. Verify node configuration (region, channel, power)
3. Review [Meshtastic troubleshooting docs](https://meshtastic.org/docs/troubleshooting/)
