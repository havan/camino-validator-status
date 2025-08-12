#!/usr/bin/env python3
"""
Camino Network Static Website Generator
Queries validators and peers data and generates a static website

Usage:
    python camino_website_generator.py [--api-url URL] [--output DIR] [--verbose]

Examples:
    python camino_website_generator.py
    python camino_website_generator.py --api-url http://192.168.1.100:9650
    python camino_website_generator.py --output my_website --verbose

API Endpoints used:
    - POST /ext/P - platform.getCurrentValidators
    - POST /ext/info - info.peers
"""

import requests
import json
import os
import argparse
from datetime import datetime
from typing import Dict, List, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class CaminoWebsiteGenerator:
    def __init__(self, base_url: str = "http://127.0.0.1:9650", output_dir: str = "out"):
        self.base_url = base_url.rstrip('/')
        self.output_dir = output_dir
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'Camino-Website-Generator/1.0'
        })
        
    def create_output_directory(self):
        """Create output directory structure"""
        dirs = [self.output_dir, f"{self.output_dir}/css", f"{self.output_dir}/js"]
        for dir_path in dirs:
            os.makedirs(dir_path, exist_ok=True)
        logger.info(f"Created output directories in {self.output_dir}")

    def format_timestamp(self, timestamp_str: str) -> str:
        """Convert Unix timestamp to readable format"""
        try:
            timestamp = int(timestamp_str)
            dt = datetime.fromtimestamp(timestamp)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            return "N/A"

    def format_uptime(self, uptime_str: str) -> str:
        """Format uptime percentage"""
        try:
            uptime = float(uptime_str)
            return f"{uptime:.4f}%"
        except (ValueError, TypeError):
            return "N/A"

    def get_validator_status(self, validator: Dict[str, Any]) -> str:
        """Determine validator status"""
        connected = validator.get("connected", False)
        uptime = float(validator.get("uptime", "0"))
        
        if not connected:
            return "offline"
        elif uptime >= 99.5:
            return "excellent"
        elif uptime >= 95.0:
            return "good"
        else:
            return "poor"

    def is_validator_peer(self, peer_node_id: str, validators: List[Dict]) -> bool:
        """Check if a peer is also a validator"""
        validator_node_ids = {v.get("nodeID") for v in validators}
        return peer_node_id in validator_node_ids

    def read_info_note(self) -> str:
        """Read the info-note.txt file if it exists"""
        try:
            # Get the directory where the script is located
            script_dir = os.path.dirname(os.path.abspath(__file__))
            info_note_path = os.path.join(script_dir, "info-note.txt")
            
            if os.path.exists(info_note_path):
                with open(info_note_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:
                        logger.info(f"Read info note from {info_note_path}")
                        return content
            else:
                logger.info("No info-note.txt file found")
            return ""
        except Exception as e:
            logger.error(f"Error reading info-note.txt: {e}")
            return ""

    def fetch_validators(self) -> List[Dict[str, Any]]:
        """Fetch current validators data"""
        try:
            logger.info("Fetching validators data...")
            
            payload = {
                "jsonrpc": "2.0",
                "method": "platform.getCurrentValidators",
                "params": {},
                "id": 1
            }
            
            response = self.session.post(f"{self.base_url}/ext/P", json=payload)
            response.raise_for_status()
            
            data = response.json()
            if "result" in data and "validators" in data["result"]:
                validators = data["result"]["validators"]
                logger.info(f"Successfully fetched {len(validators)} validators")
                return validators
            else:
                logger.error("Unexpected response format for validators")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching validators: {e}")
            return []

    def fetch_current_node_info(self) -> Dict[str, Any]:
        """Fetch current node ID, version, and IP"""
        try:
            logger.info("Fetching current node information...")
            
            # Get node ID
            node_id_payload = {
                "jsonrpc": "2.0",
                "method": "info.getNodeID",
                "params": {},
                "id": 1
            }
            
            # Get node version
            version_payload = {
                "jsonrpc": "2.0",
                "method": "info.getNodeVersion",
                "params": {},
                "id": 1
            }
            
            # Get node IP
            ip_payload = {
                "jsonrpc": "2.0",
                "method": "info.getNodeIP",
                "params": {},
                "id": 1
            }
            
            # Fetch all data
            node_id_response = self.session.post(f"{self.base_url}/ext/info", json=node_id_payload)
            version_response = self.session.post(f"{self.base_url}/ext/info", json=version_payload)
            ip_response = self.session.post(f"{self.base_url}/ext/info", json=ip_payload)
            
            node_id_response.raise_for_status()
            version_response.raise_for_status()
            ip_response.raise_for_status()
            
            node_id_data = node_id_response.json()
            version_data = version_response.json()
            ip_data = ip_response.json()
            
            # Extract information
            node_id = node_id_data.get("result", {}).get("nodeID", "")
            version_full = version_data.get("result", {}).get("version", "unknown")
            node_ip = ip_data.get("result", {}).get("ip", "127.0.0.1:9650")
            
            # Parse version to get only the part after the slash
            version = version_full.split("/")[-1] if "/" in version_full else version_full
            
            if node_id:
                logger.info(f"Current node ID: {node_id}")
                logger.info(f"Current node version: {version}")
                logger.info(f"Current node IP: {node_ip}")
                
                return {
                    "nodeID": node_id,
                    "ip": node_ip,
                    "publicIP": node_ip,
                    "version": version,
                    "lastSent": datetime.utcnow().isoformat() + "Z",
                    "lastReceived": datetime.utcnow().isoformat() + "Z",
                    "observedUptime": "100",
                    "observedSubnetUptimes": {},
                    "trackedSubnets": [],
                    "benched": [],
                    "isSelf": True  # Mark as self node
                }
            else:
                logger.error("Could not get node ID")
                return {}
                
        except Exception as e:
            logger.error(f"Error fetching current node info: {e}")
            return {}

    def fetch_peers(self) -> List[Dict[str, Any]]:
        """Fetch current peers data and include current node"""
        try:
            logger.info("Fetching peers data...")
            
            payload = {
                "jsonrpc": "2.0",
                "method": "info.peers",
                "params": {},
                "id": 1
            }
            
            response = self.session.post(f"{self.base_url}/ext/info", json=payload)
            response.raise_for_status()
            
            data = response.json()
            peers = []
            if "result" in data and "peers" in data["result"]:
                peers = data["result"]["peers"]
                logger.info(f"Successfully fetched {len(peers)} external peers")
                
                # Parse version strings for all peers
                for peer in peers:
                    if "version" in peer and "/" in peer["version"]:
                        peer["version"] = peer["version"].split("/")[-1]
            else:
                logger.error("Unexpected response format for peers")
            
            # Add current node to peers list since it doesn't appear in its own peers list
            current_node = self.fetch_current_node_info()
            if current_node:
                peers.append(current_node)
                logger.info(f"Added current node to peers list: {current_node.get('nodeID')}")
            
            logger.info(f"Total peers including self: {len(peers)}")
            return peers
                
        except Exception as e:
            logger.error(f"Error fetching peers: {e}")
            return []

    def generate_html(self, validators: List[Dict], peers: List[Dict], network_name: str) -> str:
        """Generate HTML content"""
        
        # Format network name for display
        display_network_name = network_name.capitalize()
        
        # Add special styling for testnet
        network_class = "network-testnet" if network_name.lower() in ["columbus", "testnet"] else "network-mainnet"
        
        # Create a map of node IDs to versions from peers
        peer_versions = {peer.get('nodeID'): peer.get('version', 'N/A') for peer in peers}
        
        # Read info note content
        info_note_content = self.read_info_note()
        info_note_html = ""
        if info_note_content:
            # Trust the file content - no HTML escaping
            info_note_html = f"""
            <div class="info-note">
                <p>ℹ️ {info_note_content}</p>
            </div>"""
        
        # Count online and offline validators
        online_count = sum(1 for v in validators if v.get('connected', False))
        offline_count = len(validators) - online_count
        total_validators = len(validators)
        
        # Calculate percentages
        online_percentage = (online_count / total_validators * 100) if total_validators > 0 else 0
        offline_percentage = (offline_count / total_validators * 100) if total_validators > 0 else 0
        
        html_template = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{display_network_name} Network Status - Camino</title>
    <link rel="stylesheet" href="css/style.css">
</head>
<body>
    <header>
        <h1>{display_network_name} Network Status</h1>
        <div class="network-badge {network_class}">{display_network_name} Network</div>
        <p>Last updated: <span id="utc-time">{timestamp}</span> | <span id="local-time">Loading local time...</span></p>
        <button id="theme-toggle" class="theme-toggle" aria-label="Toggle theme">
            <span class="theme-icon">🌙</span>
        </button>
    </header>
    
    <main>
        <section class="validators-section">
            <h2>Validators ({validator_count})</h2>
            {info_note}
            <div class="stats-row">
                <div class="stat-card validator-online">
                    <h3>Online</h3>
                    <div class="stat-number">{online_count}</div>
                    <div class="stat-percentage">{online_percentage:.1f}%</div>
                </div>
                <div class="stat-card validator-offline">
                    <h3>Offline</h3>
                    <div class="stat-number">{offline_count}</div>
                    <div class="stat-percentage">{offline_percentage:.1f}%</div>
                </div>
            </div>
            <div class="table-container">
                <table id="validators-table">
                    <thead>
                        <tr>
                            <th>Node ID</th>
                            <th>Version</th>
                            <th>Uptime</th>
                            <th>Status</th>
                            <th>Start Time</th>
                            <th>End Time</th>
                        </tr>
                    </thead>
                    <tbody>
                        {validators_rows}
                    </tbody>
                </table>
            </div>
        </section>
        
        <section class="peers-section">
            <h2>Network Peers ({peer_count})</h2>
            <div class="stats-row">
                <div class="stat-card">
                    <h3>Total Peers</h3>
                    <div class="stat-number">{peer_count}</div>
                </div>
                <div class="stat-card">
                    <h3>Validator Peers</h3>
                    <div class="stat-number">{validator_peer_count}</div>
                </div>
                <div class="stat-card">
                    <h3>Non-Validator Peers</h3>
                    <div class="stat-number">{non_validator_peer_count}</div>
                </div>
            </div>
            <div class="table-container">
                <table id="peers-table">
                    <thead>
                        <tr>
                            <th>Node ID</th>
                            <th>IP Address</th>
                            <th>Version</th>
                            <th>Last Sent</th>
                            <th>Last Received</th>
                            <th>Is Validator</th>
                        </tr>
                    </thead>
                    <tbody>
                        {peers_rows}
                    </tbody>
                </table>
            </div>
        </section>
    </main>
    
    <script src="js/script.js"></script>
</body>
</html>"""

        # Generate validator rows
        validator_rows = []
        for validator in validators:
            node_id = validator.get('nodeID', 'N/A')
            uptime = self.format_uptime(validator.get('uptime', '0'))
            status = self.get_validator_status(validator)
            start_time = self.format_timestamp(validator.get('startTime', '0'))
            end_time = self.format_timestamp(validator.get('endTime', '0'))
            
            # Get version from peers list
            version = peer_versions.get(node_id, 'N/A')
            
            # Apply status class to uptime value
            uptime_class = f"uptime-{status}"
            
            # Simple Online/Offline for status column
            is_online = validator.get('connected', False)
            online_status = "Online" if is_online else "Offline"
            status_class = "status-online" if is_online else "status-offline"
            
            # Add row class for offline validators
            row_class = "" if is_online else "validator-offline-row"
            
            row = f"""
                    <tr class="{row_class}">
                        <td class="node-id copyable" data-copy="{node_id}">{node_id}</td>
                        <td>{version}</td>
                        <td class="uptime {uptime_class}">{uptime}</td>
                        <td class="{status_class}">{online_status}</td>
                        <td>{start_time}</td>
                        <td>{end_time}</td>
                    </tr>"""
            validator_rows.append(row)
        
        # Count validator peers vs non-validator peers
        validator_peer_count = sum(1 for peer in peers if self.is_validator_peer(peer.get('nodeID', ''), validators))
        non_validator_peer_count = len(peers) - validator_peer_count
        
        # Generate peer rows
        peer_rows = []
        for peer in peers:
            node_id = peer.get('nodeID', 'N/A')
            ip_address = peer.get('publicIP', peer.get('ip', 'N/A'))
            is_validator = self.is_validator_peer(node_id, validators)
            is_self = peer.get('isSelf', False)
            
            if is_validator:
                validator_status = "✓ Validator"
                validator_class = "is-validator"
            else:
                validator_status = "Peer Only"
                validator_class = "peer-only"
            
            # Format timestamps for peers
            last_sent = peer.get('lastSent', 'N/A')
            last_received = peer.get('lastReceived', 'N/A')
            
            if last_sent != 'N/A' and 'T' in last_sent:
                try:
                    dt = datetime.fromisoformat(last_sent.replace('Z', '+00:00'))
                    last_sent = dt.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    pass
            
            if last_received != 'N/A' and 'T' in last_received:
                try:
                    dt = datetime.fromisoformat(last_received.replace('Z', '+00:00'))
                    last_received = dt.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    pass
            
            row = f"""
                    <tr class="{validator_class}">
                        <td class="node-id copyable" data-copy="{node_id}">{node_id}</td>
                        <td class="copyable" data-copy="{ip_address}">{ip_address}</td>
                        <td>{peer.get('version', 'N/A')}</td>
                        <td>{last_sent}</td>
                        <td>{last_received}</td>
                        <td class="validator-status">{validator_status}</td>
                    </tr>"""
            peer_rows.append(row)
        
        return html_template.format(
            display_network_name=display_network_name,
            network_class=network_class,
            timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            validator_count=len(validators),
            online_count=online_count,
            offline_count=offline_count,
            online_percentage=online_percentage,
            offline_percentage=offline_percentage,
            peer_count=len(peers),
            validator_peer_count=validator_peer_count,
            non_validator_peer_count=non_validator_peer_count,
            validators_rows=''.join(validator_rows),
            peers_rows=''.join(peer_rows),
            info_note=info_note_html
        )

    def generate_css(self) -> str:
        """Generate CSS styles"""
        return """/* Camino Network Status Styles */
:root {
    /* Light theme colors */
    --bg-gradient-start: #667eea;
    --bg-gradient-end: #764ba2;
    --bg-primary: white;
    --bg-secondary: #f7fafc;
    --text-primary: #333;
    --text-secondary: #4a5568;
    --text-tertiary: #718096;
    --border-color: #e2e8f0;
    --shadow-color: rgba(0,0,0,0.1);
    --header-bg: rgba(255, 255, 255, 0.95);
    --info-bg: #e6fffa;
    --info-border: #81e6d9;
    --info-text: #234e52;
    --validator-row-bg: #f0fff4;
    --offline-row-bg: #fddfdf;
    --hover-bg: #f7fafc;
    --link-color: #2563eb;
    --link-hover-color: #1d4ed8;
    --link-visited-color: #7c3aed;
}

[data-theme="dark"] {
    /* Dark theme colors */
    --bg-gradient-start: #1a202c;
    --bg-gradient-end: #2d3748;
    --bg-primary: #2d3748;
    --bg-secondary: #1a202c;
    --text-primary: #e2e8f0;
    --text-secondary: #cbd5e0;
    --text-tertiary: #a0aec0;
    --border-color: #4a5568;
    --shadow-color: rgba(0,0,0,0.3);
    --header-bg: rgba(45, 55, 72, 0.95);
    --info-bg: #2c5282;
    --info-border: #2b6cb5;
    --info-text: #bee3f8;
    --validator-row-bg: #1a365d;
    --offline-row-bg: #4a2c2c;
    --hover-bg: #374151;
    --link-color: #60a5fa;
    --link-hover-color: #93c5fd;
    --link-visited-color: #a78bfa;
}

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background: linear-gradient(135deg, var(--bg-gradient-start) 0%, var(--bg-gradient-end) 100%);
    min-height: 100vh;
    color: var(--text-primary);
    transition: background 0.3s ease, color 0.3s ease;
}

header {
    background: var(--header-bg);
    padding: 2rem;
    text-align: center;
    box-shadow: 0 2px 10px var(--shadow-color);
    position: relative;
}

header h1 {
    color: var(--text-secondary);
    font-size: 2.5rem;
    margin-bottom: 0.5rem;
}

header p {
    color: var(--text-tertiary);
    font-size: 1.1rem;
}

.network-badge {
    display: inline-block;
    background: var(--bg-gradient-start);
    color: white;
    padding: 0.5rem 1rem;
    border-radius: 20px;
    font-weight: 600;
    font-size: 1rem;
    margin: 0.5rem 0 1rem 0;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.network-badge.network-testnet {
    background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
}

.network-badge.network-mainnet {
    background: linear-gradient(135deg, var(--bg-gradient-start) 0%, var(--bg-gradient-end) 100%);
}

[data-theme="dark"] .network-badge {
    background: var(--link-color);
}

[data-theme="dark"] .network-badge.network-testnet {
    background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
}

[data-theme="dark"] .network-badge.network-mainnet {
    background: linear-gradient(135deg, var(--link-color) 0%, var(--link-hover-color) 100%);
}

/* Link styling for better visibility */
a {
    color: var(--link-color);
    text-decoration: underline;
    transition: color 0.2s ease;
}

a:hover {
    color: var(--link-hover-color);
    text-decoration: underline;
}

a:visited {
    color: var(--link-visited-color);
}

/* Links in info-note */
.info-note a {
    color: var(--link-color);
    font-weight: 500;
}

.info-note a:hover {
    color: var(--link-hover-color);
}

.theme-toggle {
    position: absolute;
    top: 1rem;
    right: 1rem;
    background: transparent;
    border: 2px solid var(--text-secondary);
    border-radius: 50%;
    width: 40px;
    height: 40px;
    cursor: pointer;
    font-size: 1.2rem;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: transform 0.3s ease;
    z-index: 10;
}

.theme-toggle:hover {
    transform: scale(1.1);
}

main {
    max-width: 1480px;
    margin: 2rem auto;
    padding: 0 1rem;
}

section {
    background: var(--bg-primary);
    border-radius: 12px;
    padding: 2rem;
    margin-bottom: 2rem;
    box-shadow: 0 4px 20px var(--shadow-color);
}

section h2 {
    color: var(--text-secondary);
    font-size: 1.8rem;
    margin-bottom: 1.5rem;
    border-bottom: 3px solid var(--bg-gradient-start);
    padding-bottom: 0.5rem;
}

.info-note {
    background: var(--info-bg);
    border: 1px solid var(--info-border);
    border-radius: 6px;
    padding: 1rem;
    margin-bottom: 1.5rem;
    color: var(--info-text);
}

.info-note p {
    margin: 0;
    font-size: 0.95rem;
}

.table-container {
    overflow-x: auto;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 1rem;
}

th, td {
    padding: 1rem;
    text-align: left;
    border-bottom: 1px solid var(--border-color);
}

th {
    background: var(--bg-secondary);
    font-weight: 600;
    color: var(--text-secondary);
    position: sticky;
    top: 0;
}

tr:hover {
    background: var(--hover-bg);
}

.node-id {
    font-family: 'Courier New', monospace;
    font-size: 0.9rem;
    max-width: 300px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

/* Copyable elements */
.copyable {
    position: relative;
    cursor: pointer;
    transition: background-color 0.2s ease;
}

.copyable:hover::after {
    content: "📋 Copy";
    position: absolute;
    top: 50%;
    right: 0;
    transform: translateY(-50%);
    background: var(--bg-gradient-start);
    color: white;
    padding: 0.25rem 0.5rem;
    border-radius: 4px;
    font-size: 0.75rem;
    white-space: nowrap;
    z-index: 10;
    pointer-events: none;
}

.copyable.copied::after {
    content: "✓ Copied!" !important;
    background: #22c55e !important;
}

.uptime {
    font-weight: 500;
}

/* Uptime coloring based on status */
.uptime-excellent {
    color: #22c55e;
    font-weight: 600;
}

.uptime-good {
    color: #eab308;
    font-weight: 600;
}

.uptime-poor {
    color: #ef4444;
    font-weight: 600;
}

.uptime-offline {
    color: #9ca3af;
    font-weight: 600;
}

/* Status column (Online/Offline) */
.status-online {
    color: #22c55e;
    font-weight: 600;
}

.status-offline {
    color: #ef4444;
    font-weight: 600;
}

.stats-row {
    display: flex;
    gap: 1rem;
    margin-bottom: 2rem;
    flex-wrap: wrap;
}

.stat-card {
    background: linear-gradient(135deg, var(--bg-gradient-start) 0%, var(--bg-gradient-end) 100%);
    color: white;
    padding: 1.5rem;
    border-radius: 8px;
    text-align: center;
    flex: 1;
    min-width: 150px;
}

.stat-card.validator-online {
    background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%);
}

.stat-card.validator-offline {
    background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
}

.stat-card h3 {
    margin: 0 0 0.5rem 0;
    font-size: 0.9rem;
    opacity: 0.9;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.stat-number {
    font-size: 2rem;
    font-weight: bold;
    margin: 0;
}

.stat-percentage {
    font-size: 1.2rem;
    opacity: 0.95;
    margin-top: 0.25rem;
}

.is-validator {
    background-color: var(--validator-row-bg);
}

.validator-offline-row {
    background-color: var(--offline-row-bg);
}

.validator-offline-row:hover {
    background-color: var(--offline-row-bg);
    opacity: 0.95;
}

.validator-status {
    font-weight: 500;
}

.is-validator .validator-status {
    color: #38a169;
}

[data-theme="dark"] .is-validator .validator-status {
    color: #68d391;
}

/* Search input styling */
.search-input {
    width: 100%;
    max-width: 300px;
    padding: 0.5rem;
    margin-bottom: 1rem;
    border: 2px solid var(--border-color);
    border-radius: 6px;
    font-size: 1rem;
    background: var(--bg-primary);
    color: var(--text-primary);
}

@media (max-width: 768px) {
    header {
        padding: 1rem;
    }
    
    header h1 {
        font-size: 2rem;
    }
    
    .theme-toggle {
        position: static;
        margin: 1rem auto 0;
    }
    
    section {
        padding: 1rem;
    }
    
    th, td {
        padding: 0.5rem;
        font-size: 0.9rem;
    }
    
    .node-id {
        max-width: 120px;
    }
    
    .copyable:hover::after {
        display: none;
    }
}

/* Loading animation */
.loading {
    display: inline-block;
    width: 20px;
    height: 20px;
    border: 3px solid rgba(102, 126, 234, 0.3);
    border-radius: 50%;
    border-top-color: var(--bg-gradient-start);
    animation: spin 1s ease-in-out infinite;
}

@keyframes spin {
    to { transform: rotate(360deg); }
}"""

    def generate_js(self) -> str:
        """Generate JavaScript functionality"""
        return """// Camino Network Status JavaScript
document.addEventListener('DOMContentLoaded', function() {
    console.log('Camino Network Status loaded');
    
    // Initialize theme
    initializeTheme();
    
    // Update timestamp to user's timezone
    updateTimestampToLocalTimezone();
    
    // Add sorting functionality to tables
    addTableSorting();
    
    // Add search functionality
    addSearchFunctionality();
    
    // Add copy functionality
    addCopyFunctionality();
    
    // Auto-refresh every 5 minutes
    // setInterval(refreshData, 5 * 60 * 1000);
});

function initializeTheme() {
    const themeToggle = document.getElementById('theme-toggle');
    const themeIcon = themeToggle.querySelector('.theme-icon');
    
    // Check for saved theme preference or default to browser preference
    const savedTheme = localStorage.getItem('theme');
    const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const initialTheme = savedTheme || (systemPrefersDark ? 'dark' : 'light');
    
    // Apply initial theme
    setTheme(initialTheme);
    
    // Add theme toggle functionality
    themeToggle.addEventListener('click', () => {
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
        const newTheme = currentTheme === 'light' ? 'dark' : 'light';
        setTheme(newTheme);
        localStorage.setItem('theme', newTheme);
    });
    
    // Listen for system theme changes
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
        if (!localStorage.getItem('theme')) {
            setTheme(e.matches ? 'dark' : 'light');
        }
    });
    
    function setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        themeIcon.textContent = theme === 'dark' ? '☀️' : '🌙';
    }
}

function updateTimestampToLocalTimezone() {
    const utcElement = document.getElementById('utc-time');
    const localElement = document.getElementById('local-time');
    
    if (utcElement && localElement) {
        const utcTimestamp = utcElement.textContent.replace(' UTC', '');
        try {
            // Parse the UTC timestamp and convert to local timezone
            const utcDate = new Date(utcTimestamp + ' UTC');
            
            // Format local time with timezone
            const options = {
                year: 'numeric',
                month: '2-digit', 
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit',
                timeZoneName: 'short'
            };
            
            const formattedLocalDate = utcDate.toLocaleString(undefined, options);
            localElement.textContent = formattedLocalDate;
        } catch (error) {
            console.warn('Could not convert timestamp to local timezone:', error);
            localElement.textContent = 'Local time unavailable';
        }
    }
}

function addTableSorting() {
    const tables = document.querySelectorAll('table');
    tables.forEach(table => {
        const headers = table.querySelectorAll('th');
        headers.forEach((header, index) => {
            header.style.cursor = 'pointer';
            header.addEventListener('click', () => sortTable(table, index));
        });
    });
}

function sortTable(table, columnIndex) {
    const tbody = table.querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    rows.sort((a, b) => {
        const aText = a.cells[columnIndex].textContent.trim();
        const bText = b.cells[columnIndex].textContent.trim();
        
        // Try to parse as numbers first
        const aNum = parseFloat(aText.replace(/[^0-9.-]/g, ''));
        const bNum = parseFloat(bText.replace(/[^0-9.-]/g, ''));
        
        if (!isNaN(aNum) && !isNaN(bNum)) {
            return aNum - bNum;
        }
        
        return aText.localeCompare(bText);
    });
    
    rows.forEach(row => tbody.appendChild(row));
}

function addSearchFunctionality() {
    const sections = document.querySelectorAll('section');
    sections.forEach(section => {
        const table = section.querySelector('table');
        if (!table) return;
        
        const searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.placeholder = 'Search...';
        searchInput.className = 'search-input';
        
        section.insertBefore(searchInput, section.querySelector('.table-container'));
        
        searchInput.addEventListener('input', (e) => {
            filterTable(table, e.target.value);
        });
    });
}

function filterTable(table, searchTerm) {
    const tbody = table.querySelector('tbody');
    const rows = tbody.querySelectorAll('tr');
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        if (text.includes(searchTerm.toLowerCase())) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function addCopyFunctionality() {
    const copyableElements = document.querySelectorAll('.copyable');
    
    copyableElements.forEach(element => {
        element.addEventListener('click', async function(e) {
            e.preventDefault();
            e.stopPropagation();
            
            const textToCopy = this.getAttribute('data-copy');
            if (!textToCopy || textToCopy === 'N/A') return;
            
            try {
                // Try modern clipboard API first
                if (navigator.clipboard && window.isSecureContext) {
                    await navigator.clipboard.writeText(textToCopy);
                } else {
                    // Fallback for older browsers or non-HTTPS
                    const textArea = document.createElement('textarea');
                    textArea.value = textToCopy;
                    textArea.style.position = 'fixed';
                    textArea.style.left = '-999999px';
                    textArea.style.top = '-999999px';
                    document.body.appendChild(textArea);
                    textArea.focus();
                    textArea.select();
                    document.execCommand('copy');
                    textArea.remove();
                }
                
                // Show copied feedback
                this.classList.add('copied');
                setTimeout(() => {
                    this.classList.remove('copied');
                }, 2000);
                
                console.log('Copied to clipboard:', textToCopy);
            } catch (err) {
                console.error('Failed to copy:', err);
                // Could show an error message to the user here
            }
        });
    });
}

function refreshData() {
    // This would be used if implementing real-time updates
    console.log('Refreshing data...');
    // Implementation would depend on whether you want client-side refresh
    // or just regenerate the static files periodically
}"""

    def save_files(self, html_content: str, css_content: str, js_content: str):
        """Save generated files to disk"""
        files = [
            (f"{self.output_dir}/index.html", html_content),
            (f"{self.output_dir}/css/style.css", css_content),
            (f"{self.output_dir}/js/script.js", js_content)
        ]
        
        for file_path, content in files:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            logger.info(f"Saved {file_path}")

    def generate_website(self):
        """Main method to generate the complete website"""
        logger.info("Starting website generation...")
        logger.info(f"API URL: {self.base_url}")
        logger.info(f"Output directory: {self.output_dir}")
        
        # Create output directory
        self.create_output_directory()
        
        # Test connectivity and get network name
        network_name = "Unknown"
        try:
            logger.info("Testing API connectivity...")
            test_response = self.session.post(f"{self.base_url}/ext/info", 
                                            json={"jsonrpc": "2.0", "method": "info.getNetworkName", "params": {}, "id": 1},
                                            timeout=10)
            test_response.raise_for_status()
            network_info = test_response.json()
            if "result" in network_info and "networkName" in network_info["result"]:
                network_name = network_info["result"]["networkName"]
                logger.info(f"Connected to network: {network_name}")
            else:
                logger.warning("Could not determine network name")
        except Exception as e:
            logger.error(f"Failed to connect to Camino node at {self.base_url}: {e}")
            print(f"Error: Cannot connect to Camino node at {self.base_url}")
            print("Please check that:")
            print("1. The Camino node is running")
            print("2. The API URL is correct")
            print("3. The node's API is accessible")
            return False
        
        # Fetch data
        validators = self.fetch_validators()
        peers = self.fetch_peers()
        
        if not validators and not peers:
            logger.error("No data retrieved from the API")
            print("Error: No data could be retrieved from the Camino node")
            return False
        
        # Generate content
        html_content = self.generate_html(validators, peers, network_name)
        css_content = self.generate_css()
        js_content = self.generate_js()
        
        # Save files
        self.save_files(html_content, css_content, js_content)
        
        logger.info(f"Website generated successfully in {self.output_dir}/")
        logger.info(f"Network: {network_name}")
        logger.info(f"Found {len(validators)} validators and {len(peers)} peers")
        return True

def main():
    parser = argparse.ArgumentParser(description="Generate Camino Network status website")
    parser.add_argument(
        "--api-url", 
        default="http://127.0.0.1:9650",
        help="Camino node API URL (default: http://127.0.0.1:9650)"
    )
    parser.add_argument(
        "--output", 
        default="out",
        help="Output directory (default: out)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create generator instance
    generator = CaminoWebsiteGenerator(args.api_url, args.output)
    
    # Generate the website
    success = generator.generate_website()
    
    if success:
        print(f"✓ Website generated successfully!")
        print(f"📁 Output: {args.output}/")
        print(f"🌐 Open {args.output}/index.html in your browser to view the results.")
    else:
        print("✗ Website generation failed. Check the logs above for details.")
        exit(1)

if __name__ == "__main__":
    main()