#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
目录扫描器
使用字典文件对目标URL进行敏感目录扫描
默认使用 aspx.txt 作为字典
"""

import requests
import sys
import argparse
import time
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed


# 常见的HTTP状态码及其含义
STATUS_CODES = {
    200: "OK",
    201: "Created",
    204: "No Content",
    301: "Moved Permanently",
    302: "Found",
    304: "Not Modified",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    500: "Internal Server Error",
    502: "Bad Gateway",
    503: "Service Unavailable",
}


def load_wordlist(wordlist_file):
    """加载字典文件"""
    paths = []
    try:
        with open(wordlist_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                path = line.strip()
                if path and not path.startswith("#"):
                    paths.append(path)
        return paths
    except FileNotFoundError:
        print(f"[-] 错误: 找不到字典文件: {wordlist_file}")
        sys.exit(1)
    except Exception as e:
        print(f"[-] 错误: 读取字典文件失败: {e}")
        sys.exit(1)


def scan_path(base_url, path, timeout, verify_ssl, headers):
    """扫描单个路径"""
    url = urljoin(base_url, path)
    
    # 移除重复的斜杠
    url = url.replace("://", "://").replace("//", "/")
    if url.startswith("https:/"):
        url = url.replace("https:/", "https://", 1)
    else:
        url = url.replace("http:/", "http://", 1)
    
    try:
        response = requests.get(
            url, 
            timeout=timeout, 
            verify=verify_ssl,
            headers=headers,
            allow_redirects=False
        )
        return {
            "url": url,
            "path": path,
            "status": response.status_code,
            "size": len(response.content),
            "redirect": response.headers.get("Location", "")
        }
    except requests.exceptions.Timeout:
        return {"url": url, "path": path, "status": 0, "size": 0, "redirect": "", "error": "Timeout"}
    except requests.exceptions.ConnectionError:
        return {"url": url, "path": path, "status": 0, "size": 0, "redirect": "", "error": "Connection Error"}
    except Exception as e:
        return {"url": url, "path": path, "status": 0, "size": 0, "redirect": "", "error": str(e)}


def scan_directory(base_url, wordlist_file, threads=10, timeout=5, delay=0, 
                   verify_ssl=True, user_agent=None, status_filter=None):
    """目录扫描主函数"""
    
    # 清理URL
    if not base_url.startswith(("http://", "https://")):
        base_url = "http://" + base_url
    if base_url.endswith("/"):
        base_url = base_url[:-1]
    
    # 加载字典
    paths = load_wordlist(wordlist_file)
    
    # 设置请求头
    headers = {
        "User-Agent": user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    # 状态码过滤器 - 默认显示可能有趣的页面
    if status_filter is None:
        status_filter = [200, 201, 204, 301, 302, 403]
    
    print(f"[*] 目录扫描器启动")
    print(f"[*] 目标URL: {base_url}")
    print(f"[*] 字典文件: {wordlist_file}")
    print(f"[*] 字典条目: {len(paths)}")
    print(f"[*] 线程数: {threads}")
    print(f"[*] 超时时间: {timeout}秒")
    print("-" * 70)
    
    results = []
    scanned = 0
    total = len(paths)
    
    with ThreadPoolExecutor(max_workers=threads) as executor:
        future_to_path = {}
        
        for path in paths:
            future = executor.submit(scan_path, base_url, path, timeout, verify_ssl, headers)
            future_to_path[future] = path
            
            # 添加延迟
            if delay > 0:
                time.sleep(delay)
        
        for future in as_completed(future_to_path):
            scanned += 1
            result = future_to_path[future]
            
            try:
                scan_result = future.result()
                
                if "error" in scan_result:
                    if scanned % 50 == 0:
                        print(f"[*] 已扫描: {scanned}/{total} (错误: {scan_result.get('error', 'N/A')})")
                    continue
                
                status = scan_result["status"]
                
                # 根据状态码过滤
                if status in status_filter:
                    results.append(scan_result)
                    status_text = STATUS_CODES.get(status, "Unknown")
                    size = scan_result["size"]
                    
                    if status in [301, 302]:
                        print(f"[+] {scan_result['path']} -> {status} ({status_text}) -> {scan_result['redirect']}")
                    else:
                        print(f"[+] {scan_result['path']} -> {status} ({status_text}) [Size: {size}]")
                
                # 每50个打印进度
                if scanned % 50 == 0:
                    print(f"[*] 扫描进度: {scanned}/{total}")
                    
            except Exception as e:
                pass
    
    print("-" * 70)
    print(f"[*] 扫描完成! 共扫描 {total} 个路径")
    print(f"[+] 发现 {len(results)} 个可能存在的路径")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="目录扫描器 - 使用字典扫描敏感目录和文件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s http://example.com                    # 使用默认字典扫描
  %(prog)s http://example.com -w dict.txt        # 使用自定义字典
  %(prog)s http://example.com -t 20               # 增加线程数
  %(prog)s http://example.com -s 200,403         # 只显示200和403状态码
  %(prog)s http://example.com --no-ssl          # 禁用SSL验证
        """
    )
    
    parser.add_argument("url", help="目标URL (如: http://example.com)")
    parser.add_argument("-w", "--wordlist", default="aspx.txt", 
                       help="字典文件路径 (默认: aspx.txt)")
    parser.add_argument("-t", "--threads", type=int, default=10, help="线程数 (默认: 10)")
    parser.add_argument("-to", "--timeout", type=int, default=5, help="超时秒数 (默认: 5)")
    parser.add_argument("-d", "--delay", type=float, default=0, help="请求间隔秒数 (默认: 0)")
    parser.add_argument("-s", "--status", type=str, 
                       help="要显示的状态码, 逗号分隔 (如: 200,403)")
    parser.add_argument("-ua", "--user-agent", type=str, help="自定义User-Agent")
    parser.add_argument("--no-ssl", action="store_true", help="禁用SSL验证")
    
    args = parser.parse_args()
    
    # 解析状态码过滤器
    status_filter = None
    if args.status:
        try:
            status_filter = [int(s.strip()) for s in args.status.split(",")]
        except ValueError:
            print("[-] 错误: 状态码必须是数字")
            sys.exit(1)
    
    # 检查字典文件是否存在
    import os
    if not os.path.exists(args.wordlist):
        print(f"[-] 错误: 找不到字典文件: {args.wordlist}")
        sys.exit(1)
    
    # 开始扫描
    results = scan_directory(
        base_url=args.url,
        wordlist_file=args.wordlist,
        threads=args.threads,
        timeout=args.timeout,
        delay=args.delay,
        verify_ssl=not args.no_ssl,
        user_agent=args.user_agent,
        status_filter=status_filter
    )
    
    # 可选: 保存结果
    if results:
        output_file = "scan_results.txt"
        try:
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(f"扫描目标: {args.url}\n")
                f.write(f"字典文件: {args.wordlist}\n")
                f.write(f"发现路径数: {len(results)}\n")
                f.write("=" * 70 + "\n\n")
                for r in results:
                    f.write(f"{r['path']} -> {r['status']}\n")
            print(f"\n[*] 结果已保存到: {output_file}")
        except Exception as e:
            print(f"\n[-] 保存结果失败: {e}")
    
    print(f"\n[*] 扫描完成")


if __name__ == "__main__":
    main()
