"""
Free Fire 1.16.0 (2018) Dedicated Multi-Port Authentic Server
=============================================================
Fully mimics the official 2018 Garena / 111dots Free Fire backend:
- UDP Port 53   : Built-in DNS spoofer for Wi-Fi mobile devices
- TCP Port 80   : HTTP Version check & plain HTTP MSDK OAuth fallback
- TCP Port 443  : HTTPS Secure SSL MSDK OAuth with full SAN certificate
- TCP Port 3000 : Main Il2Cpp Protobuf Game Protocol & Version check
- TCP Port 10010: Lobby TCP Heartbeat & Presence

Compatible with unmodified Free Fire 1.16.0 APK and patched clients.
"""

import sys
import os
import json
import time
import socket
import ssl
import struct
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs

# Force unbuffered output so logs appear instantly
sys.stdout.reconfigure(line_buffering=True, write_through=True)
sys.stderr.reconfigure(line_buffering=True, write_through=True)

# Ensure local imports work
SERVER_DIR = os.path.dirname(os.path.abspath(__file__))
if SERVER_DIR not in sys.path:
    sys.path.insert(0, SERVER_DIR)

# Dual-logging to both console and server.log
LOG_FILE_PATH = os.path.join(SERVER_DIR, "server.log")
class LoggerTee:
    def __init__(self, filename, stream):
        self.file = open(filename, "a", encoding="utf-8", buffering=1)
        self.stream = stream
    def write(self, data):
        try:
            self.stream.write(data)
            self.stream.flush()
        except Exception:
            pass
        try:
            if hasattr(self, 'file') and not self.file.closed:
                self.file.write(data)
                self.file.flush()
        except Exception:
            pass
    def flush(self):
        try:
            self.stream.flush()
        except BaseException:
            pass
        try:
            if hasattr(self, 'file') and not self.file.closed:
                self.file.flush()
        except BaseException:
            pass

sys.stdout = LoggerTee(LOG_FILE_PATH, sys.stdout)
sys.stderr = LoggerTee(LOG_FILE_PATH, sys.stderr)

from protocol.proto_builder import (
    build_login_res,
    build_wallet_res,
    build_backpack_res,
    build_profile_list_res,
    build_unlock_profile_res,
    build_skills_res,
    build_ranking_info_res,
    build_platform_profile_res,
    build_daily_bonus_res,
    build_modify_nickname_res,
    build_change_clothes_res,
    decode_packed_varints,
    parse_protobuf_fields
)
from protocol.json_builder import (
    normalize_avatar_id,
    build_login_res_json,
    build_platform_profile_res_json,
    build_wallet_res_json,
    build_backpack_res_json,
    build_profile_list_res_json,
    build_skills_res_json,
    build_unlock_profile_res_json,
    build_profile_res_json,
    build_modify_nickname_res_json,
    build_ranking_info_res_json,
    build_purchase_res_json,
    build_open_bundle_res_json,
    build_open_treasure_box_res_json,
    build_account_info_with_presence_json,
    build_static_json_response
)
from protocol.tcp_lobby import (
    TcpLobbyManager,
    extract_account_id_from_auth,
    set_match_endpoint,
    set_tcp_client_local_host,
)
from protocol.udp_match import MatchRegistry, UDPMatchServer
from database.storage import PlayerDatabase

tcp_lobby_mgr = TcpLobbyManager()

HTTP_PORT = 3000
HTTP_STANDARD_PORT = 80
HTTPS_PORT = 443
TCP_PORT = 10010
UDP_MATCH_PORT = 10100
DEFAULT_WIFI_IP = "192.168.1.2"

CERT_FILE = os.path.join(SERVER_DIR, "cert.pem")
KEY_FILE = os.path.join(SERVER_DIR, "key.pem")

db = PlayerDatabase()
match_registry = MatchRegistry(db_loader=db.get_by_id)
udp_match_server = UDPMatchServer(host="0.0.0.0", port=UDP_MATCH_PORT, registry=match_registry)
set_match_endpoint(match_registry, udp_port=UDP_MATCH_PORT, default_host=DEFAULT_WIFI_IP)

HTTP_OPCODES = {
    0: "LogEvent",
    1: "Login",
    2: "Register",
    3: "FacebookLogin",
    4: "FacebookRegister",
    5: "PlatformLogin",
    6: "ChooseRegion",
    7: "PlatformRegister",
    8: "GetPlatformProfile",
    9: "AccountMatchStats",
    10: "GetWallet",
    11: "GetBackpack",
    12: "Billboard",
    13: "GetFriend",
    14: "GetFriendRequestList",
    15: "RemoveFriend",
    16: "DeclineFriendRequest",
    17: "ConfirmFriendRequest",
    18: "RequestAddingFriend",
    19: "FuzzySearchAccountByName",
    20: "GetAccountInfoByAccountID",
    21: "GetFacebookFriend",
    22: "GetPlatformFriends",
    23: "GetStore",
    24: "Purchase",
    25: "OpenTreasureBox",
    26: "GetRecommendedFriend",
    27: "Leaderboard",
    28: "GetPlayerStats",
    29: "GetAttendanceList",
    30: "AttendanceSignin",
    31: "ChooseLoadout",
    32: "LinkFacebookAccount",
    33: "PlatformGuestBind",
    34: "Logout",
    35: "GetTopNDailyLeaderboard",
    36: "GetDailyLeaderboardByAccountID",
    37: "GetAnnouncement",
    38: "GetSplashBanner",
    39: "GetPresenceByAccountIds",
    40: "GetCBTGiftsAnnouncement",
    41: "ReadCBTGiftsAnnouncement",
    42: "NewPlayerSignin",
    43: "GetNewPlayerRewardsList",
    44: "GetActivityDesc",
    45: "GetActivityInfo",
    46: "GetActivityRewards",
    47: "CSVConfig",
    48: "GetMatchDailyBonus",
    49: "CreateClan",
    50: "RequestJoinClan",
    51: "GetClanApplicantListByClanID",
    52: "ApproveJoinClanApplication",
    53: "DeclineJoinClanApplication",
    54: "InviteToClan",
    55: "ApproveJoinClanInvitation",
    56: "ChangeMemberTypeByCaptain",
    57: "ReassignCaptain",
    58: "RemoveClanMember",
    59: "QuitClan",
    60: "GetClanInfoByClanID",
    61: "GetClanInfoByClanName",
    62: "FuzzySearchClanByName",
    63: "GetClanMembers",
    64: "ModifyClanInfo",
    65: "GetRandomClanList",
    66: "OpenBundle",
    67: "GetProfiles",
    68: "GetSkills",
    69: "SelectProfile",
    70: "UnlockProfile",
    71: "EquipSkill",
    72: "ChangeClothes",
    73: "ModifyNickname",
    74: "DismissClan",
    75: "GetPlayerRankingInfo",
    76: "GetMailList",
    77: "ReadMail",
    78: "GetMatchStatsHistory",
    79: "ChooseBanner",
    80: "ChooseHeadPic",
    81: "ChooseSlots",
    82: "GetRoomList"
}

OPCODE_NAMES = {v.lower(): k for k, v in HTTP_OPCODES.items()}


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """Multi-threaded plain HTTP server."""
    daemon_threads = True
    allow_reuse_address = True

    def get_request(self):
        newsock, fromaddr = self.socket.accept()
        newsock.settimeout(15.0)
        newsock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 3))
        return newsock, fromaddr


class ThreadedSSLServer(ThreadingMixIn, HTTPServer):
    """
    Multi-threaded HTTPS server with per-connection SSL wrapping.
    Logs every TLS handshake, client IP, and SNI hostname.
    """
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass, ssl_context):
        super().__init__(server_address, RequestHandlerClass)
        self.ssl_context = ssl_context

    def get_request(self):
        newsock, fromaddr = self.socket.accept()
        newsock.settimeout(15.0)
        newsock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 3))
        try:
            conn = self.ssl_context.wrap_socket(newsock, server_side=True)
            sni = getattr(conn, "server_name", None) or "None"
            print(f"[HTTPS SSL] TLS connection established from {fromaddr[0]}:{fromaddr[1]} (SNI: {sni})")
            return conn, fromaddr
        except ssl.SSLError as e:
            print(f"[HTTPS SSL ERROR] TLS Handshake failed from {fromaddr[0]}:{fromaddr[1]}: {e}")
            try:
                newsock.close()
            except Exception:
                pass
            raise


class FF2018RequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, format, *args):
        return

    def get_host_ip(self) -> str:
        """Determine request host address for dynamic URL routing."""
        host_header = self.headers.get("Host", "")
        if host_header:
            ip = host_header.split(":")[0]
            if ip and ip not in ("localhost", "127.0.0.1", "0.0.0.0"):
                if not any(domain in ip for domain in ["garena", "freefire", "akamai", "beetalk"]):
                    return ip
        return DEFAULT_WIFI_IP

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Connection", "close")
        self.send_header("Content-Length", "0")
        self.end_headers()
        self.close_connection = True

    def _send_json(self, data: dict, code=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def _send_protobuf(self, body: bytes = b"", code=200):
        if not body:
            # Tag 99, wire type 0, varint 0 (3 bytes: 0x98 0x06 0x00)
            # Ensures protobuf-net always instantiates the root response object
            # preventing unhandled NullReferenceException in client IL2CPP response handlers.
            body = b"\x98\x06\x00"
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def _send_plain(self, text: str, code=200):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    # --------------------------------------------------------------------------
    # OAuth REST Handlers (Garena MSDK / Facebook SDK Mock)
    #
    # CRITICAL INVARIANTS DISCOVERED FROM IL2CPP & DEX REVERSE ENGINEERING:
    # 1. Garena MSDK GuestRegistrationHandler checks:
    #    responseHasError: `if (response.has("error")) return true;`
    #    Therefore SUCCESS responses MUST NOT CONTAIN the key "error" or "errCode"!
    # 2. getAuthResult checks:
    #    `response.getInt("expiry_time")`
    #    Therefore `expiry_time` MUST fit into a 32-bit signed integer (< 2147483647)!
    # 3. GuestAccountRegRequest expects `uid` (Long) and `password` (String).
    # --------------------------------------------------------------------------
    def handle_oauth(self, path: str, method: str) -> bool:
        low_path = path.lower()
        client_ip = self.client_address[0]
        # 30 days valid 32-bit timestamp
        valid_32bit_expiry = int(time.time()) + (30 * 86400)

        # 1. Guest Registration: /oauth/guest/register
        if "guest/register" in low_path:
            resp = {
                "uid": 100000001,
                "password": "ff2018_guest_password",
                "open_id": "100000001",
                "access_token": "ff2018_guest_token",
                "refresh_token": "ff2018_guest_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 3
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Guest Registered -> UID 100000001 for {client_ip})")
            return True

        # 2. Guest Token Grant: /oauth/guest/token/grant or /oauth/guest/token
        if "guest/token/grant" in low_path or "guest/token" in low_path:
            resp = {
                "open_id": "100000001",
                "access_token": "ff2018_guest_token",
                "refresh_token": "ff2018_guest_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 3
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Guest Token Granted -> OpenID 100000001 for {client_ip})")
            return True

        # 3. Facebook Exchange: /oauth/token/facebook/exchange
        if "facebook" in low_path:
            resp = {
                "open_id": "100000001",
                "access_token": "ff2018_fb_token",
                "refresh_token": "ff2018_fb_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 4
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Facebook Token Exchanged -> OpenID 100000001 for {client_ip})")
            return True

        # 4. VK Exchange: /oauth/token/vk/exchange/v2
        if "vk" in low_path:
            resp = {
                "open_id": "100000001",
                "access_token": "ff2018_vk_token",
                "refresh_token": "ff2018_vk_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 5
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK VK Token Exchanged -> OpenID 100000001 for {client_ip})")
            return True

        # 5. Standard Token / Login: /oauth/token, /oauth/login, /oauth/token/exchange
        if any(k in low_path for k in ["/oauth/token", "/oauth/login", "token/exchange", "oauth/garena"]):
            resp = {
                "open_id": "100000001",
                "access_token": "ff2018_token",
                "refresh_token": "ff2018_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 1
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Token Granted -> OpenID 100000001 for {client_ip})")
            return True

        # 6. Token Inspection: /oauth/token/inspect
        if "inspect" in low_path:
            token = "ff2018_guest_token"
            try:
                parsed = urlparse(self.path)
                q = parse_qs(parsed.query)
                if "token" in q and q["token"]:
                    token = q["token"][0]
            except Exception:
                pass

            resp = {
                "platform": 3 if "guest" in token else 1,
                "open_id": "100000001",
                "access_token": token,
                "refresh_token": "ff2018_guest_refresh",
                "expiry_time": valid_32bit_expiry
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Token Inspected -> Valid for {client_ip})")
            return True

        # 6b. User Info: /oauth/user/info/get
        if "user/info" in low_path:
            resp = {
                "nickname": "SMOKEY-DEV",
                "icon": "",
                "gender": 1,
                "open_id": "100000001",
                "result": 0
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK User Info for {client_ip})")
            return True

        # 7. App Info Get: /app/info/get
        if "app/info" in low_path:
            resp = {
                "app_id": 100067,
                "app_name": "Free Fire",
                "app_icon": "",
                "orientation": 0
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (App Info for {client_ip})")
            return True

        # 8. Feedback / Analytics: /app/feedback, /analytics
        if any(k in low_path for k in ["feedback", "analytics", "logevent"]):
            self._send_json({"result": 0})
            return True

        # 8b. MSDK Rebate Options: /pay/rebate/options/get
        if "rebate" in low_path:
            self._send_json({"result": [], "rebates": [], "options": []})
            print(f"[{method}] --> 200 OK (MSDK Rebate Options for {client_ip})")
            return True

        # 9. Generic OAuth / Garena API fallback
        if (
            low_path.startswith("oauth")
            or "/oauth" in low_path
            or "/api/" in low_path
            or "/app/" in low_path
            or "connect.garena" in self.headers.get("Host", "").lower()
        ):
            resp = {
                "open_id": "100000001",
                "access_token": "ff2018_token",
                "refresh_token": "ff2018_refresh",
                "expiry_time": valid_32bit_expiry,
                "platform": 1
            }
            self._send_json(resp)
            print(f"[{method}] --> 200 OK (MSDK Generic OAuth Route: /{path} for {client_ip})")
            return True

        return False

    # --------------------------------------------------------------------------
    # GET Handlers (Version check, CDN, OAuth, Status)
    # --------------------------------------------------------------------------
    def do_GET(self):
        client_ip = self.client_address[0]
        parsed = urlparse(self.path)
        path = parsed.path.strip("/")
        host_ip = self.get_host_ip()

        print(f"[HTTP] <-- GET {self.path} (Host: {self.headers.get('Host', '')} from {client_ip})")

        try:
            # 1. Check OAuth REST APIs
            if self.handle_oauth(path, "GET"):
                return

            # 1b. Certificate download for Android device: /cert.crt, /cert, /download, /ca
            if path in ("cert.crt", "cert.pem", "cert", "download", "ca"):
                cert_path = os.path.join(SERVER_DIR, "cert.crt")
                if os.path.isfile(cert_path):
                    with open(cert_path, "rb") as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-x509-ca-cert")
                    self.send_header("Content-Disposition", 'attachment; filename="cert.crt"')
                    self.send_header("Content-Length", str(len(content)))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(content)
                    self.wfile.flush()
                    self.close_connection = True
                    print(f"[HTTP] --> 200 OK (Served CA Certificate 'cert.crt' to {client_ip})")
                    return

            # 1c. Web browser landing page for easy CA certificate install
            accept = self.headers.get("Accept", "")
            ua = self.headers.get("User-Agent", "")
            if path in ("", "index.html", "home") and ("text/html" in accept or "Mozilla" in ua or "Chrome" in ua):
                html = (
                    "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                    "<meta name='viewport' content='width=device-width, initial-scale=1'>"
                    "<title>FF 2018 CA Certificate</title>"
                    "<style>"
                    "body{font-family:sans-serif;background:#121212;color:#fff;text-align:center;padding:40px 16px;margin:0}"
                    ".card{background:#1e1e1e;max-width:440px;margin:0 auto;padding:28px 20px;border-radius:14px;box-shadow:0 6px 24px rgba(0,0,0,0.6)}"
                    "h1{color:#ff9800;font-size:22px;margin:0 0 12px 0}"
                    "p{color:#bbb;font-size:14px;line-height:1.5;margin:0 0 24px 0}"
                    ".btn{display:inline-block;background:#ff9800;color:#000;font-weight:bold;font-size:17px;padding:14px 28px;border-radius:8px;text-decoration:none;box-shadow:0 4px 12px rgba(255,152,0,0.3)}"
                    ".btn:hover{background:#ffa726}"
                    ".steps{text-align:left;background:#282828;padding:16px 18px;border-radius:10px;font-size:13px;color:#ccc;margin-top:24px}"
                    ".steps strong{color:#ff9800}"
                    ".steps ol{padding-left:18px;margin:8px 0 0 0}"
                    ".steps li{margin-bottom:8px}"
                    "</style></head><body>"
                    "<div class='card'>"
                    "<h1>FF 2018 CA Certificate</h1>"
                    "<p>Tap below to download the security certificate for Free Fire 1.16.0:</p>"
                    "<a class='btn' href='/cert.crt' download>Download CA Certificate (cert.crt)</a>"
                    "<div class='steps'>"
                    "<strong>How to Install on Android:</strong>"
                    "<ol>"
                    "<li>Tap the orange button to download <b>cert.crt</b>.</li>"
                    "<li>Open phone <b>Settings</b> &rarr; search <b>Install certificate</b> (or Security &rarr; Encryption & credentials).</li>"
                    "<li>Select <b>CA certificate</b> (tap 'Install anyway' if prompted).</li>"
                    "<li>Choose the downloaded <b>cert.crt</b>.</li>"
                    "</ol>"
                    "</div>"
                    "</div>"
                    "</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(html)
                self.wfile.flush()
                self.close_connection = True
                print(f"[HTTP] --> 200 OK (Served CA Certificate Landing Page to {client_ip})")
                return

            # 2. CDN endpoint: /cdn/... or static assets
            if path.startswith("cdn") or "abhotupdates" in path.lower():
                rel = path[3:].strip("/\\") if path.startswith("cdn") else path.strip("/\\")
                cdn_file = os.path.join(SERVER_DIR, "cdn", os.path.basename(rel))
                if rel and os.path.isfile(cdn_file):
                    with open(cdn_file, "rb") as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(content)))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(content)
                    self.wfile.flush()
                    self.close_connection = True
                    print(f"[HTTP] --> 200 OK (Served CDN file '{os.path.basename(rel)}', {len(content)} bytes)")
                    return
                else:
                    self._send_plain("")
                    print(f"[HTTP] --> 200 OK (CDN fallback empty for '{rel}')")
                    return

            # 3. Version check endpoints: /live/ver.php, /live/versioninfo, /live, /ver.php, etc.
            if (
                path in ("live/versioninfo", "live", "versioninfo", "live/ver.php", "ver.php", "")
                or "ver.php" in path
                or "versioninfo" in path
                or path.startswith("live")
            ):
                qs = parse_qs(parsed.query)
                client_ver = qs.get("version", ["1.16.0"])[0]

                ver_info = {
                    "code": 0,
                    "is_server_open": True,
                    "billboard_msg": "",
                    "remote_version": client_ver,
                    "cdn_url": f"http://{host_ip}:{HTTP_PORT}/cdn/",
                    "server_url": f"http://{host_ip}:{HTTP_PORT}/",
                    "is_review_server": False,
                    "appstore_url": "",
                    "force_to_restart_app": False
                }
                self._send_json(ver_info)
                print(f"[HTTP] --> 200 OK (VersionInfo for {client_ver} -> server_url: http://{host_ip}:{HTTP_PORT}/)")
                return

            # Default status check
            self._send_plain("OK")
            print(f"[HTTP] --> 200 OK (Status Check)")

        except Exception as e:
            print(f"[HTTP] Error handling GET {self.path}: {e}")
            import traceback
            traceback.print_exc()

    # --------------------------------------------------------------------------
    # POST Handlers (MSDK OAuth + FF 1.16.0 Il2Cpp Game Protocol)
    # --------------------------------------------------------------------------
    def do_POST(self):
        client_ip = self.client_address[0]
        parsed = urlparse(self.path)
        path = parsed.path.strip("/")
        host_ip = self.get_host_ip()

        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len) if content_len > 0 else b""

        # 1. Check OAuth REST APIs FIRST before parsing as protobuf!
        if self.handle_oauth(path, "POST"):
            return

        # 2. Version check via POST (if requested)
        if "ver.php" in path or "versioninfo" in path or path.startswith("live"):
            ver_info = {
                "code": 0,
                "is_server_open": True,
                "billboard_msg": "",
                "remote_version": "1.16.0",
                "cdn_url": f"http://{host_ip}:{HTTP_PORT}/cdn/",
                "server_url": f"http://{host_ip}:{HTTP_PORT}/",
                "is_review_server": False,
                "appstore_url": "",
                "force_to_restart_app": False
            }
            self._send_json(ver_info)
            print(f"[HTTP] --> 200 OK (POST VersionInfo -> server_url: http://{host_ip}:{HTTP_PORT}/)")
            return

        # 3. Game API Protobuf Endpoints
        endpoint = path.split("/")[-1] if path else ""
        if not endpoint:
            try:
                local_port = self.server.server_address[1]
                if local_port > 30000:
                    endpoint = str(local_port - 30000)
            except Exception:
                pass
        action_name = endpoint
        if endpoint.isdigit():
            op_num = int(endpoint)
            action_name = HTTP_OPCODES.get(op_num, endpoint)

        print(f"[HTTP] <-- POST /{path} (Endpoint: '{endpoint}' -> Action: '{action_name}', {len(body)} bytes from {client_ip})")
        print(f"[HTTP Headers] {dict(self.headers)}")
        try:
            with open(os.path.join(SERVER_DIR, "last_post_body.bin"), "wb") as f:
                f.write(body)
        except Exception:
            pass

        # Detect JSON vs Protobuf wire protocol (FF 1.16.0 uses EHttpDataType.Json = 1)
        is_json = True
        json_body = {}
        stripped_body = body.strip() if body else b""
        if stripped_body:
            if stripped_body.startswith(b"{") or stripped_body.startswith(b"["):
                try:
                    parsed_body = json.loads(stripped_body.decode("utf-8", errors="ignore"))
                    if isinstance(parsed_body, dict):
                        json_body = parsed_body
                    is_json = True
                except Exception:
                    is_json = False
            elif "json" in self.headers.get("Content-Type", "").lower():
                is_json = True
            else:
                is_json = False

        def send_proto_or_json(json_payload: dict, proto_bytes: bytes = b""):
            if is_json:
                self._send_json(json_payload)
            else:
                self._send_protobuf(proto_bytes)

        try:
            req_fields = parse_protobuf_fields(body) if body and not is_json else {}

            # Resolve active account (token_<id>_<ts> or Bearer header, defaulting to 100000001)
            account = db.get_by_id(100000001)
            tok = str(json_body.get("login_token", "") or self.headers.get("Authorization", "")).strip()
            if tok.lower().startswith("bearer "):
                tok = tok[7:].strip()
            if tok.startswith("token_"):
                parts = tok.split("_")
                if len(parts) >= 2 and parts[1].isdigit():
                    found = db.get_by_id(int(parts[1]), fallback_default=False)
                    if found:
                        account = found

            # ------------------------------------------------------------------
            # Opcode 1, 2, 3, 4, 5: Login & Registration (Opcode 7 = PlatformRegister)
            # ------------------------------------------------------------------
            if action_name.lower() == "platformregister" or endpoint == "7":
                res_json = build_static_json_response(7, account)
                send_proto_or_json(res_json, b"")
                print(f"[HTTP] --> 200 OK {'JSON' if is_json else 'PROTOBUF'} (PlatformRegister)")
                return

            if (
                action_name.lower() in ("login", "register", "facebooklogin", "facebookregister", "platformlogin")
                or endpoint in ("1", "2", "3", "4", "5")
            ):
                open_id = ""
                if is_json and "open_id" in json_body:
                    open_id = str(json_body["open_id"])
                elif 23 in req_fields and isinstance(req_fields[23][0], bytes):
                    try:
                        open_id = req_fields[23][0].decode("utf-8", errors="ignore")
                    except Exception:
                        pass

                account = db.get_or_create(open_id=open_id)

                if is_json:
                    res_json = build_login_res_json(account, host_ip=host_ip)
                    self._send_json(res_json)
                    print(f"[HTTP] --> 200 OK JSON (Login successful: ID {account['account_id']}, Nick: '{account['nickname']}', Region: '{res_json['region']}', Lobby: {host_ip}:10010)")
                    return
                else:
                    res_data = build_login_res(account, host_ip=host_ip)
                    self._send_protobuf(res_data)
                    print(f"[HTTP] --> 200 OK PROTOBUF (Login successful: ID {account['account_id']}, Nick: '{account['nickname']}', Region: '{account.get('region', 'IND')}', Lobby: {host_ip}:10010)")
                    return

            # ------------------------------------------------------------------
            # Opcode 6: ChooseRegion
            # ------------------------------------------------------------------
            if action_name.lower() == "chooseregion" or endpoint == "6":
                req_region = str(json_body.get("region", "")).strip() if is_json else ""
                if req_region:
                    account["region"] = req_region
                    db.save()
                region = account.get("region", "IND")
                if is_json:
                    res_json = {"region": str(region)}
                    self._send_json(res_json)
                    print(f"[HTTP] --> 200 OK JSON (ChooseRegion: '{region}')")
                    return
                else:
                    res_data = build_login_res(account, host_ip=host_ip)
                    self._send_protobuf(res_data)
                    print(f"[HTTP] --> 200 OK PROTOBUF (ChooseRegion: '{region}')")
                    return

            # ------------------------------------------------------------------
            # Opcode 8: Get Platform Profile
            # ------------------------------------------------------------------
            if action_name.lower() == "getplatformprofile" or endpoint == "8":
                if is_json:
                    self._send_json(build_platform_profile_res_json(account))
                    print(f"[HTTP] --> 200 OK JSON (PlatformProfile: '{account.get('nickname', 'SMOKEY-DEV')}')")
                else:
                    self._send_protobuf(build_platform_profile_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (PlatformProfile: '{account.get('nickname', 'SMOKEY-DEV')}')")
                return

            # ------------------------------------------------------------------
            # Opcode 10: Get Wallet
            # ------------------------------------------------------------------
            if action_name.lower() == "getwallet" or endpoint == "10":
                if is_json:
                    self._send_json(build_wallet_res_json(account))
                    print(f"[HTTP] --> 200 OK JSON (Wallet: {account.get('coins', 0)} Gold, {account.get('gems', 0)} Gems)")
                else:
                    self._send_protobuf(build_wallet_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (Wallet: {account.get('coins', 0)} Gold, {account.get('gems', 0)} Gems)")
                return

            # ------------------------------------------------------------------
            # Opcode 11: Get Backpack
            # ------------------------------------------------------------------
            if action_name.lower() == "getbackpack" or endpoint == "11":
                if is_json:
                    self._send_json(build_backpack_res_json(account))
                    print(f"[HTTP] --> 200 OK JSON (Backpack: {len(account.get('owned_items', []))} items, head_pic={account.get('head_pic')}, banner={account.get('banner_id')}, slots={account.get('slots')})")
                else:
                    self._send_protobuf(build_backpack_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (Backpack: {len(account.get('owned_items', []))} items)")
                return

            # ------------------------------------------------------------------
            # Opcode 31: ChooseLoadout
            # ------------------------------------------------------------------
            if action_name.lower() == "chooseloadout" or endpoint == "31":
                loadouts = []
                if is_json and json_body and "loadouts" in json_body:
                    loadouts = [int(x) for x in json_body.get("loadouts", [])]
                elif 1 in req_fields:
                    for v in req_fields[1]:
                        if isinstance(v, int):
                            loadouts.append(int(v))
                        elif isinstance(v, bytes):
                            loadouts.extend(decode_packed_varints(v))
                db.select_loadouts(account["account_id"], loadouts)
                send_proto_or_json({}, b"")
                print(f"[HTTP] --> 200 OK {'JSON' if is_json else 'PROTOBUF'} (ChooseLoadout: {loadouts})")
                return

            # ------------------------------------------------------------------
            # Opcode 67: GetProfiles (Characters)
            # ------------------------------------------------------------------
            if action_name.lower() == "getprofiles" or endpoint == "67":
                active_aid = normalize_avatar_id(account.get("active_avatar_id", 102000004))
                if active_aid != account.get("active_avatar_id"):
                    account["active_avatar_id"] = active_aid
                    db.select_avatar(account["account_id"], active_aid)

                if is_json:
                    res_json = build_profile_list_res_json(account)
                    self._send_json(res_json)
                    print(f"[HTTP] --> 200 OK JSON (Profiles: {len(res_json['profiles'])} chars, active={active_aid})")
                else:
                    self._send_protobuf(build_profile_list_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (Profiles: active avatar {active_aid})")
                return

            # ------------------------------------------------------------------
            # Opcode 68: GetSkills
            # ------------------------------------------------------------------
            if action_name.lower() == "getskills" or endpoint == "68":
                if is_json:
                    self._send_json(build_skills_res_json(account))
                    print(f"[HTTP] --> 200 OK JSON (Skills: {len(account.get('skills', []))} skills)")
                else:
                    self._send_protobuf(build_skills_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (Skills: {len(account.get('skills', []))} skills)")
                return

            # ------------------------------------------------------------------
            # Opcode 69: SelectProfile (Choose Avatar)
            # ------------------------------------------------------------------
            if action_name.lower() == "selectprofile" or endpoint == "69":
                avatar_id = account.get("active_avatar_id", 102000004)
                if is_json and json_body and "avatar_id" in json_body:
                    avatar_id = normalize_avatar_id(json_body["avatar_id"])
                    db.select_avatar(account["account_id"], avatar_id)
                elif 1 in req_fields and req_fields[1]:
                    avatar_id = normalize_avatar_id(req_fields[1][0])
                    db.select_avatar(account["account_id"], avatar_id)
                send_proto_or_json({}, b"")
                print(f"[HTTP] --> 200 OK {'JSON' if is_json else 'PROTOBUF'} (SelectProfile: active avatar {avatar_id})")
                return

            # ------------------------------------------------------------------
            # Opcode 70: UnlockProfile (Unlock / Level-Up Character)
            # ------------------------------------------------------------------
            if action_name.lower() == "unlockprofile" or endpoint == "70":
                avatar_id = account.get("active_avatar_id", 102000004)
                unlock_level = 0
                if is_json and json_body:
                    if "avatar_id" in json_body:
                        avatar_id = int(json_body["avatar_id"])
                    unlock_level = int(json_body.get("unlock_level", 0))
                else:
                    if 1 in req_fields and req_fields[1]:
                        avatar_id = int(req_fields[1][0])
                    if 2 in req_fields and req_fields[2]:
                        unlock_level = int(req_fields[2][0])
                avatar_id = normalize_avatar_id(avatar_id)
                account, award_items = db.unlock_profile(account["account_id"], avatar_id, unlock_level)

                if is_json:
                    self._send_json(build_unlock_profile_res_json(account, avatar_id, award_items))
                    print(f"[HTTP] --> 200 OK JSON (UnlockProfile: avatar {avatar_id}, awards={award_items})")
                else:
                    self._send_protobuf(build_unlock_profile_res(account, avatar_id))
                    print(f"[HTTP] --> 200 OK PROTOBUF (UnlockProfile: avatar {avatar_id})")
                return

            # ------------------------------------------------------------------
            # Opcode 71: EquipSkill
            # ------------------------------------------------------------------
            if action_name.lower() == "equipskill" or endpoint == "71":
                avatar_id = account.get("active_avatar_id", 102000004)
                slot_id = 0
                skill_id = 0
                if is_json and json_body:
                    avatar_id = normalize_avatar_id(json_body.get("avatar_id", avatar_id))
                    slot_id = int(json_body.get("slot_id", 0))
                    skill_id = int(json_body.get("skill_id", 0))
                else:
                    if 1 in req_fields and req_fields[1]:
                        avatar_id = normalize_avatar_id(req_fields[1][0])
                    if 2 in req_fields and req_fields[2]:
                        slot_id = int(req_fields[2][0])
                    if 3 in req_fields and req_fields[3]:
                        skill_id = int(req_fields[3][0])

                account = db.equip_skill(account["account_id"], avatar_id, slot_id, skill_id)
                if is_json:
                    self._send_json(build_profile_res_json(account, avatar_id))
                    print(f"[HTTP] --> 200 OK JSON (EquipSkill: avatar={avatar_id}, slot={slot_id}, skill={skill_id})")
                else:
                    self._send_protobuf(build_change_clothes_res(account, avatar_id))
                    print(f"[HTTP] --> 200 OK PROTOBUF (EquipSkill: avatar={avatar_id}, slot={slot_id}, skill={skill_id})")
                return

            # ------------------------------------------------------------------
            # Opcode 72: ChangeClothes / ChooseAvatar
            # ------------------------------------------------------------------
            if action_name.lower() == "changeclothes" or endpoint == "72":
                avatar_id = account.get("active_avatar_id", 102000004)
                new_clothes = []
                skin_color = 0
                if is_json and json_body:
                    avatar_id = normalize_avatar_id(json_body.get("avatar_id", avatar_id))
                    new_clothes = [int(c) for c in json_body.get("clothes", [])]
                    skin_color = int(json_body.get("skin_color", 0))
                else:
                    if 1 in req_fields and req_fields[1]:
                        avatar_id = normalize_avatar_id(req_fields[1][0])
                    if 2 in req_fields:
                        for v in req_fields[2]:
                            if isinstance(v, int):
                                new_clothes.append(int(v))
                            elif isinstance(v, bytes):
                                new_clothes.extend(decode_packed_varints(v))
                    if 3 in req_fields and req_fields[3]:
                        skin_color = int(req_fields[3][0])

                if new_clothes or skin_color > 0:
                    account = db.update_clothes(account["account_id"], avatar_id, new_clothes, skin_color=skin_color)
                    print(f"[HTTP] Clothes updated for avatar {avatar_id}: {new_clothes}, skin_color={skin_color}")
                else:
                    db.select_avatar(account["account_id"], avatar_id)

                if is_json:
                    self._send_json(build_profile_res_json(account, avatar_id))
                    print(f"[HTTP] --> 200 OK JSON (ChangeClothes success for avatar {avatar_id})")
                else:
                    self._send_protobuf(build_change_clothes_res(account, avatar_id))
                    print(f"[HTTP] --> 200 OK PROTOBUF (ChangeClothes success for avatar {avatar_id})")
                return

            # ------------------------------------------------------------------
            # Opcode 73: ModifyNickname
            # ------------------------------------------------------------------
            if action_name.lower() == "modifynickname" or endpoint == "73":
                new_nick = ""
                if is_json and json_body:
                    new_nick = str(json_body.get("nickname", ""))
                elif 1 in req_fields and isinstance(req_fields[1][0], bytes):
                    try:
                        new_nick = req_fields[1][0].decode("utf-8", errors="ignore")
                    except Exception:
                        pass
                if new_nick:
                    db.update_nickname(account["account_id"], new_nick)
                    print(f"[HTTP] Nickname modified to '{new_nick}'")

                final_nick = new_nick or account["nickname"]
                if is_json:
                    self._send_json(build_modify_nickname_res_json(final_nick))
                    print(f"[HTTP] --> 200 OK JSON (ModifyNickname: '{final_nick}')")
                else:
                    self._send_protobuf(build_modify_nickname_res(final_nick))
                    print(f"[HTTP] --> 200 OK PROTOBUF (ModifyNickname: '{final_nick}')")
                return

            # ------------------------------------------------------------------
            # Opcode 75: GetPlayerRankingInfo
            # ------------------------------------------------------------------
            if action_name.lower() in ("getplayerrankinginfo", "playerrankinginfo") or endpoint == "75":
                if is_json:
                    self._send_json(build_ranking_info_res_json(account))
                    print(f"[HTTP] --> 200 OK JSON (RankingInfo: Rank {account.get('rank', 1)}, Points {account.get('ranking_points', 1200)})")
                else:
                    self._send_protobuf(build_ranking_info_res(account))
                    print(f"[HTTP] --> 200 OK PROTOBUF (RankingInfo: Rank {account.get('rank', 1)}, Points {account.get('ranking_points', 1200)})")
                return

            # ------------------------------------------------------------------
            # Opcode 79, 80, 81: ChooseBanner, ChooseHeadPic, ChooseSlots
            # ------------------------------------------------------------------
            if action_name.lower() in ("choosebanner", "chooseheadpic", "chooseslots") or endpoint in ("79", "80", "81"):
                if action_name.lower() == "choosebanner" or endpoint == "79":
                    val = json_body.get("banner_id") if (is_json and json_body) else (int(req_fields[1][0]) if 1 in req_fields and req_fields[1] else None)
                    if val is not None:
                        db.select_banner(account["account_id"], int(val))
                elif action_name.lower() == "chooseheadpic" or endpoint == "80":
                    val = json_body.get("head_pic") if (is_json and json_body) else (int(req_fields[1][0]) if 1 in req_fields and req_fields[1] else None)
                    if val is not None:
                        db.select_head_pic(account["account_id"], int(val))
                elif action_name.lower() == "chooseslots" or endpoint == "81":
                    slots = []
                    if is_json and json_body and "slots" in json_body:
                        slots = [int(s) for s in json_body["slots"]]
                    elif 1 in req_fields:
                        for v in req_fields[1]:
                            if isinstance(v, int):
                                slots.append(int(v))
                            elif isinstance(v, bytes):
                                slots.extend(decode_packed_varints(v))
                    if slots:
                        db.select_slots(account["account_id"], slots)
                send_proto_or_json({}, b"")
                print(f"[HTTP] --> 200 OK {'JSON' if is_json else 'PROTOBUF'} ({action_name} success)")
                return

            # ------------------------------------------------------------------
            # All Remaining HTTP Endpoints (Store, Purchase, Bundles, Boxes, Mail, Clan, etc.)
            # ------------------------------------------------------------------
            resolved_op = OPCODE_NAMES.get(action_name.lower(), int(endpoint) if endpoint.isdigit() else -1)
            if is_json and resolved_op == 20:  # GetAccountInfoByAccountID
                target_id = json_body.get("account_id")
                target_acc = (
                    db.get_by_id(int(target_id), fallback_default=False)
                    if str(target_id or "").isdigit()
                    else account
                )
                self._send_json(build_account_info_with_presence_json(target_acc or account))
                print(f"[HTTP] --> 200 OK JSON (GetAccountInfoByAccountID id={target_id})")
                return

            if is_json and resolved_op == 24:  # Purchase
                store_item_id = int(json_body.get("store_item_id", 0) or 0)
                cnt = max(1, int(json_body.get("cnt", 1) or 1))
                currency_type = int(json_body.get("currency_type", 1) or 1)
                trans_id = int(json_body.get("trans_id", 0) or 0)
                acc, item_id, qty, coins_delta, gems_delta = db.purchase_store_item(
                    account["account_id"], store_item_id, cnt, currency_type
                )
                self._send_json(build_purchase_res_json(acc, item_id, qty, coins_delta, gems_delta, trans_id))
                print(f"[HTTP] --> 200 OK JSON (Purchase store_id={store_item_id} -> item={item_id} x{qty})")
                return

            if is_json and resolved_op == 25:  # OpenTreasureBox
                treasure_id = int(json_body.get("treasure_id", 1) or 1)
                box_type = int(json_body.get("box_type", 1) or 1)
                acc, dropped_ids, bonus_coins, left_box_num = db.open_treasure_box(
                    account["account_id"], treasure_id, box_type
                )
                self._send_json(build_open_treasure_box_res_json(dropped_ids, bonus_coins, left_box_num))
                print(f"[HTTP] --> 200 OK JSON (OpenTreasureBox tid={treasure_id} btype={box_type} -> {len(dropped_ids)} drops)")
                return

            if is_json and resolved_op == 66:  # OpenBundle
                bundle_id = int(json_body.get("item_id", 0) or 0)
                acc, added_ids, del_ids = db.open_bundle(account["account_id"], bundle_id)
                self._send_json(build_open_bundle_res_json(added_ids, del_ids))
                print(f"[HTTP] --> 200 OK JSON (OpenBundle item_id={bundle_id} -> {len(added_ids)} items)")
                return

            if is_json:
                res_json = build_static_json_response(resolved_op, account)
                self._send_json(res_json)
                print(f"[HTTP] --> 200 OK JSON ({action_name} / op={resolved_op})")
            else:
                proto_bytes = build_daily_bonus_res() if resolved_op == 48 else b""
                self._send_protobuf(proto_bytes)
                print(f"[HTTP] --> 200 OK PROTOBUF ({action_name} / op={resolved_op})")
            return

        except Exception as e:
            print(f"[HTTP] Error handling POST /{path}: {e}")
            import traceback
            traceback.print_exc()
            if is_json:
                self._send_json({}, code=200)
            else:
                self._send_protobuf(b"", code=200)


# ==============================================================================
# TCP Lobby Server (Port 10010)
# ==============================================================================

def run_tcp_lobby_server(host="0.0.0.0", port=TCP_PORT):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((host, port))
        server.listen(15)
        print(f"[TCP Lobby] Listening on {host}:{port}")
    except Exception as e:
        print(f"[TCP Lobby] Failed to bind {host}:{port}: {e}")
        return

    while True:
        try:
            client, addr = server.accept()
            print(f"[TCP Lobby] Connection accepted from {addr[0]}:{addr[1]}")
            t = threading.Thread(target=handle_tcp_client, args=(client, addr), daemon=True)
            t.start()
        except Exception as e:
            print(f"[TCP Lobby] Accept error: {e}")
            break

def handle_tcp_client(client: socket.socket, addr):
    client.settimeout(300.0)
    try:
        set_tcp_client_local_host(client.getsockname()[0])
    except Exception:
        pass
    session_account_id = 100000001
    print(f"[TCP Lobby] Connection accepted from {addr[0]}:{addr[1]}")
    try:
        tcp_lobby_mgr.register_session(client, session_account_id)
        buffer = b""
        while True:
            chunk = client.recv(4096)
            if not chunk:
                break
            buffer += chunk

            # Process all complete packets in buffer
            while buffer:
                cmd = buffer[0]
                if cmd == 2:
                    # Heartbeat packet from client (can be 6 bytes: cmd=2, sub_cmd=0, len=0, or 2 bytes, or 1 byte)
                    if len(buffer) >= 6 and buffer[2:6] == b"\x00\x00\x00\x00":
                        buffer = buffer[6:]
                    elif len(buffer) >= 2 and buffer[1] == 0:
                        buffer = buffer[2:]
                    else:
                        buffer = buffer[1:]
                    client.sendall(b"\x02")
                    continue

                # Standard packet with 6-byte header: cmd (1), sub_cmd (1), len (4)
                if len(buffer) < 6:
                    break

                sub_cmd = buffer[1]
                pkt_len = struct.unpack(">I", buffer[2:6])[0]

                if len(buffer) < 6 + pkt_len:
                    break

                payload = buffer[6 : 6 + pkt_len]
                buffer = buffer[6 + pkt_len :]

                print(f"[TCP Lobby] Packet received (Cmd={cmd}, SubCmd={sub_cmd}, Len={pkt_len}) from {addr[0]}:{addr[1]}")

                if cmd == 1:
                    # Client auth handshake packet
                    token_str = payload.decode("utf-8", errors="ignore").strip()
                    session_account_id = extract_account_id_from_auth(token_str, db)
                    tcp_lobby_mgr.register_session(client, session_account_id)
                    print(f"[TCP Lobby] --> Auth received for token: '{token_str}' -> account_id={session_account_id}, sending ServerConfirmed (Cmd=2)")
                    client.sendall(b"\x02")
                else:
                    resp_pkt = tcp_lobby_mgr.handle_packet(cmd, sub_cmd, payload, session_account_id, db)
                    if resp_pkt:
                        client.sendall(resp_pkt)
                        print(f"[TCP Lobby] --> Sent Cmd={cmd} (SubCmd={sub_cmd}, Account={session_account_id}, {len(resp_pkt)}B)")

    except Exception as e:
        print(f"[TCP Lobby] Client error: {e}")
    finally:
        tcp_lobby_mgr.unregister_session(client, db)
        try:
            client.close()
        except Exception:
            pass
        print(f"[TCP Lobby] Connection closed: {addr[0]}:{addr[1]}")


# ==============================================================================
# Server Main Entrypoint (Multi-Port: 80, 443, 3000, 10010)
# ==============================================================================

def start_http_listener(port: int, name: str):
    try:
        httpd = ThreadedHTTPServer(("0.0.0.0", port), FF2018RequestHandler)
        print(f"[{name}] Listening on 0.0.0.0:{port}")
        httpd.serve_forever()
    except Exception as e:
        print(f"[{name}] Error on port {port}: {e}")

def start_https_listener(port: int, cert_file: str, key_file: str):
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert_file, key_file)
        ssl_server = ThreadedSSLServer(("0.0.0.0", port), FF2018RequestHandler, ctx)
        print(f"[HTTPS SSL] Listening on 0.0.0.0:{port} (Active with Full SAN Cert)")
        ssl_server.serve_forever()
    except Exception as e:
        print(f"[HTTPS SSL] Error on port {port}: {e}")

def run_dns_server(host_ip: str, dns_port: int = 53):
    """
    Lightweight UDP DNS Server (Port 53).
    Redirects *.garena.com, *.freefiremobile.com, *.beetalkmobile.com, facebook.com, vk.com to host_ip.
    Forwards all other queries to upstream DNS (8.8.8.8).
    Allows unmodified Android client on Wi-Fi to hit local server seamlessly.
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", dns_port))
        print(f"[DNS Port {dns_port}] Listening on 0.0.0.0:{dns_port} (Spoofing target domains -> {host_ip})")
    except Exception as e:
        print(f"[DNS WARNING] Failed to bind UDP port {dns_port}: {e}")
        return

    REDIRECT_DOMAINS = [
        "garena.com",
        "garenanow.com",
        "freefiremobile.com",
        "beetalk.com",
        "beetalkmobile.com",
        "akamaihd.net",
        "facebook.com",
        "vk.com"
    ]

    while True:
        try:
            data, addr = sock.recvfrom(2048)
            if len(data) < 12:
                continue

            # Parse query name
            idx = 12
            labels = []
            while idx < len(data):
                length = data[idx]
                if length == 0:
                    idx += 1
                    break
                idx += 1
                labels.append(data[idx:idx+length].decode("ascii", errors="ignore"))
                idx += length

            qname = ".".join(labels).lower()

            # Check if domain matches redirect targets
            should_redirect = any(qname == d or qname.endswith("." + d) for d in REDIRECT_DOMAINS)

            if should_redirect:
                tid = data[:2]
                flags = b"\x81\x80"  # Standard query response, No error
                qdcount = data[4:6]
                ancount = b"\x00\x01"  # 1 answer
                nscount = b"\x00\x00"
                arcount = b"\x00\x00"
                header = tid + flags + qdcount + ancount + nscount + arcount

                # Question section from original query
                idx = 12
                while idx < len(data) and data[idx] != 0:
                    idx += data[idx] + 1
                idx += 5
                question = data[12:idx]

                # Answer section: A record pointing to host_ip
                answer = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + socket.inet_aton(host_ip)
                response = header + question + answer
                sock.sendto(response, addr)
                print(f"[DNS] <-- Query '{qname}' from {addr[0]} -> Resolved to {host_ip}")
            else:
                # Forward to 8.8.8.8
                try:
                    fwd = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    fwd.settimeout(2.0)
                    fwd.sendto(data, ("8.8.8.8", 53))
                    fwd_resp, _ = fwd.recvfrom(2048)
                    fwd.close()
                    sock.sendto(fwd_resp, addr)
                except Exception:
                    pass
        except Exception:
            pass

def main():
    print("=" * 75)
    print("      FREE FIRE 1.16.0 (2018) DEDICATED MULTI-PORT SERVER")
    print("=" * 75)
    print(f"[Host IP]   {DEFAULT_WIFI_IP}")
    print(f"[Port 53]   UDP (Built-in DNS Server -> Spoofing to {DEFAULT_WIFI_IP})")
    print(f"[Port 80]   HTTP (Version Check, Akamai & Plain HTTP OAuth)")
    print(f"[Port 443]  HTTPS (Garena MSDK Secure OAuth & SSL CDN)")
    print(f"[Port 3000] HTTP (Il2Cpp Game Protocol Protobuf)")
    print(f"[Port 10010] TCP (Lobby Heartbeat & Presence)")
    print(f"[Port {UDP_MATCH_PORT}] UDP (Battle Royale Match Server)")
    print("=" * 75)

    # 0. Start UDP DNS Server (Port 53)
    dns_thread = threading.Thread(target=run_dns_server, args=(DEFAULT_WIFI_IP, 53), daemon=True)
    dns_thread.start()

    # 1. Start TCP Lobby Server
    tcp_thread = threading.Thread(target=run_tcp_lobby_server, daemon=True)
    tcp_thread.start()

    # 1b. Start UDP Match Server (Port 10100)
    udp_match_server.start()

    # 2. Start HTTP Port 80
    http80_thread = threading.Thread(target=start_http_listener, args=(HTTP_STANDARD_PORT, "HTTP Port 80"), daemon=True)
    http80_thread.start()

    # 3. Start HTTPS Port 443
    if os.path.isfile(CERT_FILE) and os.path.isfile(KEY_FILE):
        https_thread = threading.Thread(target=start_https_listener, args=(HTTPS_PORT, CERT_FILE, KEY_FILE), daemon=True)
        https_thread.start()
    else:
        print(f"[WARNING] SSL certificate not found at {CERT_FILE}. HTTPS Port 443 disabled.")

    # 3b. Start Auxiliary HTTP Ports (handles un-slashed concatenated URLs like :30005)
    AUX_PORTS = [30000 + i for i in range(1, 85)]
    for p in AUX_PORTS:
        aux_thread = threading.Thread(target=start_http_listener, args=(p, f"HTTP Port {p}"), daemon=True)
        aux_thread.start()

    # 4. Start HTTP Port 3000 (Main thread)
    print(f"[HTTP Port {HTTP_PORT}] Starting main game server thread...")
    try:
        main_httpd = ThreadedHTTPServer(("0.0.0.0", HTTP_PORT), FF2018RequestHandler)
        print(f"[HTTP Port {HTTP_PORT}] Listening on 0.0.0.0:{HTTP_PORT}")
        main_httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Shutting down...")
    except Exception as e:
        print(f"[Server] Main loop error: {e}")

if __name__ == "__main__":
    main()
