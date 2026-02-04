#!/usr/bin/env python3
"""
Network Subnet Planner
A Flask-based web application for planning network subnets
"""

from flask import Flask, render_template, request, jsonify, send_file
import ipaddress
import csv
import io
from datetime import datetime

app = Flask(__name__)

# Cache busting - add version number to static files
@app.context_processor
def inject_cache_buster():
    """Inject cache buster version into templates"""
    return dict(cache_bust='1.7')

# RFC1918 Private Address Ranges
RFC1918_RANGES = [
    ipaddress.ip_network('10.0.0.0/8'),
    ipaddress.ip_network('172.16.0.0/12'),
    ipaddress.ip_network('192.168.0.0/16')
]

def is_rfc1918(network):
    """Check if a network is within RFC1918 private address space"""
    net = ipaddress.ip_network(network)
    for private_range in RFC1918_RANGES:
        if net.subnet_of(private_range):
            return True
    return False

def get_vlan_from_subnet(subnet, subnet_type):
    """
    Extract VLAN ID from third octet of subnet
    Skip VLAN IDs for certain subnet types
    Never use VLAN 0 or 1
    """
    # These subnet types don't get VLAN IDs
    no_vlan_types = ['Loopbacks', 'P2P Link', 'Multi-Access Link']
    
    # Check if this subnet type should have a VLAN
    for no_vlan_type in no_vlan_types:
        if subnet_type.startswith(no_vlan_type):
            return "N/A"
    
    # Extract third octet
    network = ipaddress.ip_network(subnet)
    third_octet = int(str(network.network_address).split('.')[2])
    
    # Skip VLAN 0 and 1
    if third_octet == 0 or third_octet == 1:
        return "N/A"
    
    return third_octet

def calculate_subnets(supernet, site_name, subnet_params):
    """
    Calculate all subnets from the supernet based on user parameters
    Returns list of subnet dictionaries and any warnings/errors
    """
    results = []
    warnings = []
    errors = []
    allocated_subnets = []  # Track all allocated subnets for overlap checking
    vlan_ids_used = {}  # Track VLAN IDs and their associated subnets
    create_vlan_ids = subnet_params.get('create_vlan_ids', True)  # Get checkbox value
    
    try:
        # Parse the supernet
        super_net = ipaddress.ip_network(supernet, strict=False)
        
        # Check if supernet is RFC1918
        if not is_rfc1918(super_net):
            warnings.append(f"Warning: {supernet} is outside RFC1918 private address space")
        
        # Track current allocation point
        current_ip = super_net.network_address
        
        # Helper function to check for subnet overlaps
        def check_overlap(new_subnet):
            for existing_subnet in allocated_subnets:
                if new_subnet.overlaps(existing_subnet['network']):
                    return existing_subnet
            return None
        
        # Helper function to check VLAN ID conflicts
        def check_vlan_conflict(vlan_id, subnet_name):
            if vlan_id in vlan_ids_used:
                return vlan_ids_used[vlan_id]
            return None
        
        # Helper function to allocate a subnet
        def allocate_subnet(subnet_type, prefix_length, vlan_id=None):
            nonlocal current_ip
            
            # Calculate subnet size in addresses
            subnet_size = 2 ** (32 - prefix_length)
            
            # Align current_ip to the proper subnet boundary
            # Convert to int for math operations
            current_ip_int = int(current_ip)
            
            # Find the next properly aligned boundary
            # For a subnet of size N, the network address must be divisible by N
            remainder = current_ip_int % subnet_size
            if remainder != 0:
                # Not aligned, move to next boundary
                current_ip_int += (subnet_size - remainder)
                current_ip = ipaddress.ip_address(current_ip_int)
            
            # Now create the subnet at the properly aligned address
            temp_subnet = ipaddress.ip_network(f"{current_ip}/{prefix_length}", strict=True)
            
            # Calculate next IP for after this subnet
            next_ip = temp_subnet.broadcast_address + 1
            
            # Check if subnet fits within supernet
            if not temp_subnet.subnet_of(super_net):
                errors.append(f"Error: {subnet_type} subnet {temp_subnet} exceeds supernet boundary")
                current_ip = next_ip  # Move forward even on failure
                return None
            
            # Check for overlaps with previously allocated subnets
            overlap = check_overlap(temp_subnet)
            if overlap:
                errors.append(f"Error: {subnet_type} subnet {temp_subnet} overlaps with {overlap['type']} subnet {overlap['network']}")
                current_ip = next_ip  # Move forward even on failure
                return None
            
            # Use the properly calculated subnet
            subnet = temp_subnet
            
            # Check if subnet is RFC1918
            if not is_rfc1918(subnet):
                warnings.append(f"Warning: {subnet_type} subnet {subnet} is outside RFC1918")
            
            # Get subnet details
            hosts = list(subnet.hosts())
            first_usable = str(hosts[0]) if len(hosts) > 0 else "N/A"
            last_usable = str(hosts[-1]) if len(hosts) > 0 else "N/A"
            
            # Handle VLAN ID based on checkbox
            if create_vlan_ids:
                # Auto-calculate VLAN if not provided
                if vlan_id is None:
                    vlan_id = get_vlan_from_subnet(subnet, subnet_type)
                
                # Only check for conflicts if we actually assigned a VLAN ID
                if vlan_id != "N/A":
                    vlan_conflict = check_vlan_conflict(vlan_id, subnet_type)
                    if vlan_conflict:
                        warnings.append(f"Warning: {subnet_type} has VLAN ID {vlan_id} which conflicts with {vlan_conflict} (same third octet)")
            else:
                vlan_id = "N/A"
            
            result = {
                'type': subnet_type,
                'network': str(subnet.network_address),
                'prefix': prefix_length,
                'cidr': str(subnet),
                'mask': str(subnet.netmask),
                'first_ip': first_usable,
                'last_ip': last_usable,
                'broadcast': str(subnet.broadcast_address),
                'vlan_id': vlan_id,
                'total_ips': subnet.num_addresses,
                'usable_ips': len(hosts)
            }
            
            # Track this subnet for overlap checking
            allocated_subnets.append({
                'network': subnet,
                'type': subnet_type
            })
            
            # Track VLAN ID usage (only if feature is enabled)
            if create_vlan_ids and vlan_id != "N/A":
                vlan_ids_used[vlan_id] = subnet_type
            
            # Update current_ip to the next available address
            current_ip = next_ip
            
            return result
        
        # 1. LOOPBACKS (first subnet)
        if subnet_params.get('loopback_size'):
            loopback_prefix = int(subnet_params['loopback_size'])
            result = allocate_subnet('Loopbacks', loopback_prefix)
            if result:
                results.append(result)
        
        # 2. OOB Management
        if subnet_params.get('oob_mgt_size'):
            oob_prefix = int(subnet_params['oob_mgt_size'])
            result = allocate_subnet('OOB Management', oob_prefix)
            if result:
                results.append(result)
        
        # 3. In-band Management
        if subnet_params.get('inband_mgt_size'):
            inband_prefix = int(subnet_params['inband_mgt_size'])
            result = allocate_subnet('In-Band Management', inband_prefix)
            if result:
                results.append(result)
        
        # 4. P2P Links (always /30)
        if subnet_params.get('p2p_count'):
            p2p_count = int(subnet_params['p2p_count'])
            for i in range(p2p_count):
                result = allocate_subnet(f'P2P Link {i+1}', 30)
                if result:
                    results.append(result)
        
        # 5. Multi-Access Links (always /28)
        if subnet_params.get('multi_access_count'):
            multi_count = int(subnet_params['multi_access_count'])
            for i in range(multi_count):
                result = allocate_subnet(f'Multi-Access Link {i+1}', 28)
                if result:
                    results.append(result)
        
        # 6. Servers
        if subnet_params.get('server_size') and subnet_params.get('server_count'):
            server_prefix = int(subnet_params['server_size'])
            server_count = int(subnet_params['server_count'])
            for i in range(server_count):
                result = allocate_subnet(f'Servers {i+1}', server_prefix)
                if result:
                    results.append(result)
        
        # 7. Wireless Data
        if subnet_params.get('wireless_size') and subnet_params.get('wireless_count'):
            wireless_prefix = int(subnet_params['wireless_size'])
            wireless_count = int(subnet_params['wireless_count'])
            for i in range(wireless_count):
                result = allocate_subnet(f'Wireless Data {i+1}', wireless_prefix)
                if result:
                    results.append(result)
        
        # 8. Wired Data
        if subnet_params.get('wired_size') and subnet_params.get('wired_count'):
            wired_prefix = int(subnet_params['wired_size'])
            wired_count = int(subnet_params['wired_count'])
            for i in range(wired_count):
                result = allocate_subnet(f'Wired Data {i+1}', wired_prefix)
                if result:
                    results.append(result)
        
        # Calculate utilization
        if results:
            last_subnet = results[-1]
            last_ip = ipaddress.ip_address(last_subnet['broadcast'])
            used_addresses = int(last_ip) - int(super_net.network_address) + 1
            total_addresses = super_net.num_addresses
            utilization = (used_addresses / total_addresses) * 100
            
            summary = {
                'supernet': str(super_net),
                'site_name': site_name,
                'total_addresses': total_addresses,
                'used_addresses': used_addresses,
                'remaining_addresses': total_addresses - used_addresses,
                'utilization': f"{utilization:.2f}%"
            }
        else:
            summary = None
        
        return results, warnings, errors, summary
        
    except Exception as e:
        errors.append(f"Error: {str(e)}")
        return [], warnings, errors, None

@app.route('/')
def index():
    """Render the main page"""
    return render_template('index.html')

@app.route('/calculate', methods=['POST'])
def calculate():
    """Calculate subnets based on user input"""
    data = request.json
    
    supernet = data.get('supernet', '').strip()
    site_name = data.get('site_name', '').strip()
    subnet_params = data.get('subnet_params', {})
    
    if not supernet:
        return jsonify({'error': 'Please provide a supernet'}), 400
    
    results, warnings, errors, summary = calculate_subnets(supernet, site_name, subnet_params)
    
    return jsonify({
        'results': results,
        'warnings': warnings,
        'errors': errors,
        'summary': summary
    })

@app.route('/export_csv', methods=['POST'])
def export_csv():
    """Export results to CSV file"""
    data = request.json
    results = data.get('results', [])
    site_name = data.get('site_name', 'subnet_plan')
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        'Subnet Type', 'Network Address', 'CIDR', 'Subnet Mask', 
        'First Usable IP', 'Last Usable IP', 'Broadcast', 
        'VLAN ID', 'Total IPs', 'Usable IPs'
    ])
    
    # Write data
    for result in results:
        writer.writerow([
            result['type'],
            result['network'],
            result['cidr'],
            result['mask'],
            result['first_ip'],
            result['last_ip'],
            result['broadcast'],
            result['vlan_id'],
            result['total_ips'],
            result['usable_ips']
        ])
    
    # Prepare file for download
    output.seek(0)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{site_name}_subnet_plan_{timestamp}.csv"
    
    # Convert to bytes
    mem = io.BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)
    
    return send_file(
        mem,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )

if __name__ == '__main__':
    print("="*60)
    print("Network Subnet Planner")
    print("="*60)
    print("\nStarting Flask web server...")
    print("Open your browser and navigate to: http://localhost:5000")
    print("\nPress CTRL+C to stop the server")
    print("="*60)
    app.run(debug=True, host='0.0.0.0', port=5000)