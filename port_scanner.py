#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端口扫描器
默认扫描: 80, 443, 21, 22
支持自定义端口列表
"""

import socket
import sys
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed


def scan_port(host, port, timeout=3):
    """扫描单个端口"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False


def get_service_name(port):
    """获取常见端口的服务名称"""
    services = {
        21: "FTP",
        22: "SSH",
        23: "Telnet",
        25: "SMTP",
        53: "DNS",
        80: "HTTP",
        110: "POP3",
        143: "IMAP",
        443: "HTTPS",
        445: "SMB",
        993: "IMAPS",
        995: "POP3S",
        3306: "MySQL",
        3389: "RDP",
        5432: "PostgreSQL",
        6379: "Redis",
        8080: "HTTP-Alt",
        8443: "HTTPS-Alt",
        27017: "MongoDB",
    }
    return services.get(port, "Unknown")


def scan_ports(host, ports, threads=50, timeout=3):
    """扫描多个端口"""
    open_ports = []
    
    print(f"[*] 正在扫描 {host} 的端口...")
    print(f"[*] 目标端口: {', '.join(map(str, ports))}")
    print("-" * 50)
    
    with ThreadPoolExecutor(max_workers=threads) as executor:
        future_to_port = {
            executor.submit(scan_port, host, port, timeout): port 
            for port in ports
        }
        
        for future in as_completed(future_to_port):
            port = future_to_port[future]
            try:
                if future.result():
                    service = get_service_name(port)
                    open_ports.append((port, service))
                    print(f"[+] 端口 {port} ({service}) - 开放")
            except Exception as e:
                pass
    
    print("-" * 50)
    return sorted(open_ports)


def main():
    parser = argparse.ArgumentParser(
        description="端口扫描器 - 扫描目标主机的开放端口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s 192.168.1.1                    # 扫描默认端口 (80, 443, 21, 22)
  %(prog)s 192.168.1.1 -p 80,443,8080     # 扫描指定端口
  %(prog)s 192.168.1.1 -r 1-1000          # 扫描端口范围
  %(prog)s 192.168.1.1 -a                 # 扫描常用端口
        """
    )
    
    parser.add_argument("host", help="目标主机IP地址或域名")
    parser.add_argument("-p", "--ports", type=str, help="指定端口, 逗号分隔 (如: 80,443,8080)")
    parser.add_argument("-r", "--range", type=str, help="端口范围 (如: 1-1000)")
    parser.add_argument("-a", "--all-common", action="store_true", help="扫描常用端口")
    parser.add_argument("-t", "--threads", type=int, default=50, help="线程数 (默认: 50)")
    parser.add_argument("-to", "--timeout", type=int, default=3, help="超时时间秒 (默认: 3)")
    
    args = parser.parse_args()
    
    # 默认端口
    DEFAULT_PORTS = [80, 443, 21, 22]
    # 常用端口列表
    COMMON_PORTS = [
        21, 22, 23, 25, 53, 80, 110, 143, 443, 445,
        993, 995, 3306, 3389, 5432, 6379, 8080, 8443, 27017
    ]
    
    ports = DEFAULT_PORTS
    
    if args.all_common:
        ports = COMMON_PORTS
    elif args.ports:
        try:
            ports = [int(p.strip()) for p in args.ports.split(",")]
        except ValueError:
            print("[-] 错误: 端口必须是数字, 用逗号分隔")
            sys.exit(1)
    elif args.range:
        try:
            start, end = args.range.split("-")
            ports = list(range(int(start), int(end) + 1))
        except ValueError:
            print("[-] 错误: 端口范围格式错误 (如: 1-1000)")
            sys.exit(1)
    
    # 验证端口范围
    for port in ports:
        if port < 1 or port > 65535:
            print(f"[-] 错误: 端口 {port} 超出有效范围 (1-65535)")
            sys.exit(1)
    
    print(f"[*] 端口扫描器启动")
    print(f"[*] 目标: {args.host}")
    print()
    
    open_ports = scan_ports(args.host, ports, args.threads, args.timeout)
    
    if open_ports:
        print(f"[+] 扫描完成! 发现 {len(open_ports)} 个开放端口:")
        for port, service in open_ports:
            print(f"    - {port}/tcp ({service})")
    else:
        print("[-] 未发现开放端口")
    
    print()
    print(f"[*] 扫描完成 - {args.host}")


if __name__ == "__main__":
    main()
