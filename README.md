# Network Subnet Planner

A Flask-based web application for planning and allocating network subnets with automatic VLAN ID assignment.

## Features

- **Web-based GUI** - Modern, responsive interface
- **RFC1918 Validation** - Warns if subnets fall outside private address space
- **Multiple Subnet Types:**
  - Loopbacks (first subnet)
  - OOB Management
  - In-Band Management
  - P2P Links (/30)
  - Multi-Access Links (/28)
  - Server Networks
  - Wireless Data Networks
  - Wired Data Networks
- **Automatic VLAN ID** - Tied to third octet of subnet
- **CSV Export** - Download your subnet plan
- **Utilization Summary** - See how much of your supernet is used

## Installation

### Prerequisites
- Python 3.6 or higher
- Flask library

### Install Flask
```bash
pip install flask
```

## Usage

### 1. Start the Application
```bash
cd subnet_planner
python3 subnet_planner.py
```

### 2. Open Your Browser
Navigate to: http://localhost:5000

### 3. Fill Out the Form
- **Site Name**: Give your site a name (e.g., "London-DC1")
- **Supernet**: Enter your starting supernet in CIDR notation (e.g., "10.0.0.0/16")
- **Subnet Parameters**: 
  - For loopbacks, management, and data networks: specify prefix length
  - For P2P and multi-access: specify how many you need
  - For servers, wireless, wired: specify both size and count

### 4. Generate Plan
Click "Generate Subnet Plan" to see your results

### 5. Export to CSV
Click "Export to CSV" to download your subnet plan

## How It Works

### Subnet Allocation Order
1. **Loopbacks** - Always first, starts at supernet base address
2. **OOB Management** - Out-of-band management network
3. **In-Band Management** - In-band management network
4. **P2P Links** - Point-to-point links (always /30)
5. **Multi-Access Links** - Multi-access segments (always /28)
6. **Servers** - Server subnets
7. **Wireless Data** - Wireless user networks
8. **Wired Data** - Wired user networks

### VLAN ID Assignment
VLAN IDs are automatically assigned based on the **third octet** of each subnet.

Example:
- Subnet: 10.0.50.0/24 → VLAN ID: 50
- Subnet: 192.168.100.0/25 → VLAN ID: 100

### RFC1918 Validation
The tool checks if subnets fall within private address ranges:
- 10.0.0.0/8
- 172.16.0.0/12
- 192.168.0.0/16

Warnings are displayed if subnets fall outside these ranges.

## Example

### Input:
- Site Name: London-DC1
- Supernet: 10.10.0.0/16
- Loopbacks: /29
- OOB Management: /24
- In-Band Management: /24
- P2P Links: 10
- Multi-Access Links: 5
- Servers: /24, count 3
- Wireless: /23, count 2
- Wired: /23, count 4

### Output:
A detailed table showing all allocated subnets with:
- Network address
- CIDR notation
- Subnet mask
- First/last usable IPs
- Broadcast address
- VLAN ID
- IP count

Plus a summary showing:
- Total addresses in supernet
- Used addresses
- Remaining addresses
- Utilization percentage

## File Structure
```
subnet_planner/
├── subnet_planner.py       # Main Flask application
├── templates/
│   └── index.html          # Web interface
├── static/
│   └── style.css           # Styling
└── README.md               # This file
```

## Tips

1. **Start with loopbacks** - They're typically small (/29 or /32)
2. **Plan your management networks** - OOB and in-band typically /24
3. **P2P links** - One /30 per point-to-point connection
4. **Multi-access** - One /28 per shared segment
5. **Data networks** - Size depends on expected host count
6. **Check utilization** - Make sure you're not running out of space

## Troubleshooting

### "Subnet exceeds supernet boundary"
Your subnets are too large for the supernet. Either:
- Choose a larger supernet
- Reduce the size or count of subnets

### "Warning: Outside RFC1918"
Your subnet falls outside private address space. This is OK if intentional (e.g., using public IPs).

### Flask won't start
- Make sure Flask is installed: `pip install flask`
- Check if port 5000 is already in use
- Try a different port: modify the last line in `subnet_planner.py`

## License
Free to use and modify as needed.
