#!/usr/bin/env python3
"""
Meshtastic Signal Test Bot
Measures signal strength (SNR/RSSI) and latency between nodes.

Two modes:
1. SENDER: Periodically sends test messages with timestamps
2. RESPONDER: Receives messages, measures signal quality, calculates latency, sends reply

Both modes can run simultaneously on different nodes for bidirectional testing.
"""

import sys
import logging
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from pubsub import pub

# Try importing meshtastic interfaces
try:
    import meshtastic
    import meshtastic.serial_interface
    import meshtastic.tcp_interface
    import meshtastic.ble_interface
except ImportError:
    print("ERROR: Meshtastic library not installed!")
    print("Install with: pip install meshtastic")
    sys.exit(1)


class SignalTestBot:
    """Bot that measures signal strength and latency between nodes"""

    def __init__(self, mode: str = 'responder', interval: int = 60):
        """
        Args:
            mode: 'sender', 'responder', or 'both'
            interval: Seconds between test messages (sender mode)
        """
        self.mode = mode.lower()
        self.interval = interval
        self.interface: Optional[meshtastic.serial_interface.SerialInterface] = None
        self.my_node_id = None
        self.setup_logging()

        # Statistics tracking
        self.stats = {
            'messages_sent': 0,
            'messages_received': 0,
            'replies_sent': 0
        }

    def setup_logging(self):
        """Configure logging to file and console"""
        log_file = Path('logs') / f'signal_test_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        log_file.parent.mkdir(exist_ok=True)

        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info("Signal Test Bot initialized")
        self.logger.info(f"Mode: {self.mode}")
        if self.mode in ['sender', 'both']:
            self.logger.info(f"Send interval: {self.interval} seconds")

    def connect(self, connection_type: str, address: Optional[str] = None) -> bool:
        """
        Connect to Meshtastic node

        Args:
            connection_type: 'serial', 'tcp', or 'ble'
            address: Port/IP/MAC address (None for auto-detect on BLE)
        """
        try:
            self.logger.info(f"Connecting via {connection_type}...")

            if connection_type == 'serial':
                if not address:
                    raise ValueError("Serial port required (e.g., COM3 or /dev/ttyUSB0)")
                self.interface = meshtastic.serial_interface.SerialInterface(address)

            elif connection_type == 'tcp':
                if not address:
                    raise ValueError("IP address required (e.g., 192.168.1.100)")
                self.interface = meshtastic.tcp_interface.TCPInterface(hostname=address)

            elif connection_type == 'ble':
                # BLE can auto-discover or use specific MAC
                if address:
                    self.interface = meshtastic.ble_interface.BLEInterface(address)
                else:
                    self.interface = meshtastic.ble_interface.BLEInterface()
            else:
                raise ValueError(f"Unknown connection type: {connection_type}")

            # Get our node ID
            node_info = self.interface.getMyNodeInfo()
            if node_info:
                self.my_node_id = node_info.get('num')
                self.logger.info(f"Connected! My Node ID: {self.my_node_id:08x}")
            else:
                self.logger.warning("Connected but could not retrieve node ID")

            return True

        except Exception as e:
            self.logger.error(f"Connection failed: {e}")
            return False

    def on_receive(self, packet, interface):
        """Handle received messages"""
        try:
            # Check if it's a message we should handle
            if 'decoded' not in packet:
                return

            decoded = packet['decoded']

            # Only handle text messages
            if 'text' not in decoded:
                return

            message_text = decoded['text'].strip()
            sender_id = packet['from']
            to_id = packet.get('to', 0)

            # Ignore our own messages
            if sender_id == self.my_node_id:
                return

            # Extract signal strength data
            rx_snr = packet.get('rxSnr', None)
            rx_rssi = packet.get('rxRssi', None)
            hop_limit = packet.get('hopLimit', None)
            rx_time = packet.get('rxTime', int(time.time()))

            # Get sender info for logging
            sender_info = f"Node {sender_id:08x}"
            if 'fromId' in packet:
                sender_info = packet['fromId']

            # Check if message is a test message (contains JSON with timestamp)
            try:
                msg_data = json.loads(message_text)
                if 'type' in msg_data and msg_data['type'] in ['TEST', 'REPLY']:
                    self.handle_test_message(msg_data, sender_id, sender_info, rx_snr, rx_rssi, hop_limit, rx_time)
                    return
            except json.JSONDecodeError:
                # Not a JSON test message, ignore
                pass

        except Exception as e:
            self.logger.error(f"Error handling message: {e}", exc_info=True)

    def handle_test_message(self, msg_data: dict, sender_id: int, sender_info: str,
                           rx_snr: float, rx_rssi: float, hop_limit: int, rx_time: int):
        """Process a test message and optionally send reply"""
        msg_type = msg_data.get('type')

        if msg_type == 'TEST':
            # This is a test probe - calculate latency and send reply
            sent_timestamp = msg_data.get('timestamp', 0)
            test_num = msg_data.get('test_num', 0)

            # Calculate latency
            latency_ms = (rx_time - sent_timestamp) * 1000 if sent_timestamp else None

            # Log received test
            self.logger.info("="*70)
            self.logger.info(f"📨 TEST MESSAGE RECEIVED (#{test_num})")
            self.logger.info(f"   From: {sender_info}")
            self.logger.info(f"   SNR: {rx_snr} dB" if rx_snr is not None else "   SNR: N/A")
            self.logger.info(f"   RSSI: {rx_rssi} dBm" if rx_rssi is not None else "   RSSI: N/A")
            self.logger.info(f"   Latency: {latency_ms:.0f} ms" if latency_ms else "   Latency: N/A")
            self.logger.info(f"   Hops Remaining: {hop_limit}" if hop_limit is not None else "   Hops: N/A")
            self.logger.info("="*70)

            self.stats['messages_received'] += 1

            # Send reply if in responder or both mode
            if self.mode in ['responder', 'both']:
                self.send_reply(sender_id, test_num, rx_snr, rx_rssi, latency_ms, hop_limit, sender_info)

        elif msg_type == 'REPLY':
            # This is a reply to our test
            original_test = msg_data.get('original_test', 0)
            measured_snr = msg_data.get('snr')
            measured_rssi = msg_data.get('rssi')
            measured_latency = msg_data.get('latency_ms')
            measured_hops = msg_data.get('hops_remaining')

            self.logger.info("="*70)
            self.logger.info(f"📬 REPLY RECEIVED for Test #{original_test}")
            self.logger.info(f"   From: {sender_info}")
            self.logger.info(f"   Remote measured SNR: {measured_snr} dB" if measured_snr is not None else "   Remote SNR: N/A")
            self.logger.info(f"   Remote measured RSSI: {measured_rssi} dBm" if measured_rssi is not None else "   Remote RSSI: N/A")
            self.logger.info(f"   Remote measured Latency: {measured_latency:.0f} ms" if measured_latency else "   Remote Latency: N/A")
            self.logger.info(f"   Remote measured Hops: {measured_hops}" if measured_hops is not None else "   Remote Hops: N/A")
            self.logger.info(f"   Our RX SNR (this reply): {rx_snr} dB" if rx_snr is not None else "   Our RX SNR: N/A")
            self.logger.info(f"   Our RX RSSI (this reply): {rx_rssi} dBm" if rx_rssi is not None else "   Our RX RSSI: N/A")
            self.logger.info("="*70)

    def send_reply(self, destination_id: int, test_num: int, snr: float, rssi: float,
                   latency_ms: float, hops: int, recipient_info: str):
        """Send a reply with signal quality data"""
        try:
            reply_data = {
                'type': 'REPLY',
                'timestamp': int(time.time()),
                'original_test': test_num,
                'snr': snr,
                'rssi': rssi,
                'latency_ms': latency_ms,
                'hops_remaining': hops
            }

            reply_json = json.dumps(reply_data)
            self.interface.sendText(reply_json, destinationId=destination_id)
            self.stats['replies_sent'] += 1
            self.logger.info(f"✅ Sent reply to {recipient_info}")

        except Exception as e:
            self.logger.error(f"Failed to send reply: {e}")

    def send_test_message(self, destination_id: Optional[int] = None):
        """Send a test message (sender mode)"""
        try:
            self.stats['messages_sent'] += 1
            test_data = {
                'type': 'TEST',
                'timestamp': int(time.time()),
                'test_num': self.stats['messages_sent']
            }

            test_json = json.dumps(test_data)

            if destination_id:
                # Direct message to specific node
                self.interface.sendText(test_json, destinationId=destination_id)
                self.logger.info(f"📤 Sent test #{self.stats['messages_sent']} to Node {destination_id:08x}")
            else:
                # Broadcast to all nodes
                self.interface.sendText(test_json)
                self.logger.info(f"📤 Broadcast test #{self.stats['messages_sent']}")

        except Exception as e:
            self.logger.error(f"Failed to send test message: {e}")

    def start(self, target_node_id: Optional[int] = None):
        """Start the bot and listen for messages"""
        if not self.interface:
            self.logger.error("Not connected! Call connect() first.")
            return

        # Subscribe to message events
        pub.subscribe(self.on_receive, "meshtastic.receive")

        self.logger.info("="*70)
        self.logger.info("🚀 Signal Test Bot Started!")
        self.logger.info(f"   Mode: {self.mode.upper()}")
        if self.mode in ['sender', 'both']:
            target_info = f"Node {target_node_id:08x}" if target_node_id else "Broadcast (all nodes)"
            self.logger.info(f"   Target: {target_info}")
            self.logger.info(f"   Interval: {self.interval} seconds")
        self.logger.info("   Press Ctrl+C to stop")
        self.logger.info("="*70)

        # Keep running
        try:
            last_send_time = 0

            while True:
                current_time = time.time()

                # Send test messages if in sender or both mode
                if self.mode in ['sender', 'both']:
                    if current_time - last_send_time >= self.interval:
                        self.send_test_message(target_node_id)
                        last_send_time = current_time

                time.sleep(0.1)

        except KeyboardInterrupt:
            self.logger.info("\n" + "="*70)
            self.logger.info("🛑 Bot stopped by user")
            self.logger.info(f"   Messages sent: {self.stats['messages_sent']}")
            self.logger.info(f"   Messages received: {self.stats['messages_received']}")
            self.logger.info(f"   Replies sent: {self.stats['replies_sent']}")
            self.logger.info("="*70)
            self.stop()

    def stop(self):
        """Clean shutdown"""
        if self.interface:
            self.interface.close()
        self.logger.info("Connection closed")


def get_connection_settings() -> tuple:
    """Interactive prompt for connection settings"""
    print("\n" + "="*70)
    print("  MESHTASTIC SIGNAL TEST BOT")
    print("="*70)
    print("\nSelect connection type:")
    print("  1. USB/Serial (most reliable)")
    print("  2. WiFi/TCP (requires WiFi-enabled node)")
    print("  3. Bluetooth/BLE (wireless, short range)")
    print()

    while True:
        choice = input("Enter choice (1-3): ").strip()

        if choice == '1':
            print("\nExamples: COM3 (Windows), /dev/ttyUSB0 (Linux), /dev/cu.usbserial (Mac)")
            port = input("Enter serial port: ").strip()
            if port:
                return ('serial', port)

        elif choice == '2':
            print("\nEnter node's IP address (e.g., 192.168.1.100)")
            ip = input("IP address: ").strip()
            if ip:
                return ('tcp', ip)

        elif choice == '3':
            print("\nLeave blank for auto-discovery or enter MAC address")
            mac = input("MAC address (optional): ").strip()
            return ('ble', mac if mac else None)

        print("Invalid choice or empty input. Try again.\n")


def get_mode_settings() -> tuple:
    """Interactive prompt for bot mode"""
    print("\n" + "="*70)
    print("Select bot mode:")
    print("  1. SENDER - Send periodic test messages")
    print("  2. RESPONDER - Receive tests and send signal reports")
    print("  3. BOTH - Send tests AND respond (bidirectional testing)")
    print("="*70)

    while True:
        choice = input("\nEnter choice (1-3): ").strip()

        if choice == '1':
            mode = 'sender'
        elif choice == '2':
            mode = 'responder'
        elif choice == '3':
            mode = 'both'
        else:
            print("Invalid choice. Try again.")
            continue

        # Get interval for sender modes
        interval = 60  # default
        if mode in ['sender', 'both']:
            interval_input = input(f"\nSend interval in seconds (default 60): ").strip()
            if interval_input:
                try:
                    interval = int(interval_input)
                    if interval < 5:
                        print("Warning: Intervals < 5 seconds may cause network congestion!")
                        confirm = input("Continue? (y/n): ").strip().lower()
                        if confirm != 'y':
                            continue
                except ValueError:
                    print("Invalid number, using default (60)")
                    interval = 60

        # Get target node for sender modes
        target_node_id = None
        if mode in ['sender', 'both']:
            print("\nTarget node:")
            print("  - Leave blank to BROADCAST to all nodes")
            print("  - Or enter node ID in hex (e.g., 1a2b3c4d)")
            target_input = input("Target node ID (optional): ").strip()

            if target_input:
                try:
                    target_node_id = int(target_input, 16)
                except ValueError:
                    print("Invalid hex format, using broadcast mode")
                    target_node_id = None

        return (mode, interval, target_node_id)


def main():
    """Main entry point"""

    print("\n" + "="*70)
    print("  Meshtastic Signal Test Bot")
    print("  Measures signal strength (SNR/RSSI) and latency")
    print("="*70)

    # Get bot mode settings
    mode, interval, target_node_id = get_mode_settings()

    # Get connection settings
    conn_type, address = get_connection_settings()

    # Create and connect bot
    bot = SignalTestBot(mode=mode, interval=interval)

    if bot.connect(conn_type, address):
        bot.start(target_node_id=target_node_id)
    else:
        print("\nFailed to connect. Check settings and try again.")
        sys.exit(1)


if __name__ == "__main__":
    main()
