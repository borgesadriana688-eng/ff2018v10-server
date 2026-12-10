================================================================================
Free Fire 1.16.0 (April 2018) Dedicated Server - Release v10 (FF2018v10)
================================================================================

OVERVIEW
--------
This is the authoritative, standalone dedicated game server for Free Fire 1.16.0 
(April 2018, Unity 5.6.3f1 ARMv7 libil2cpp.so). It supports unmodified client 
binaries and provides complete backend emulation for authentication, lobby 
management, matchmaking, waiting island, and full battle royale match simulation.

SERVER COMPONENTS & PORTS
-------------------------
- UDP Port 53   : Built-in DNS Server (redirects game domains to local host)
- TCP Port 80   : HTTP Version Check, CDN manifest, and Plain OAuth fallback
- TCP Port 443  : HTTPS Secure Garena MSDK OAuth (uses cert.pem & key.pem)
- TCP Port 3000 : Main Il2Cpp Protobuf / JSON Game Protocol & Version check
- TCP Port 10010: Lobby TCP Heartbeat, Presence & Matchmaking
- UDP Port 10100: Battle Royale Match Server (Waiting Island & Bermuda)

HOW TO RUN
----------
Option 1 (Windows Batch):
  Double-click `start_server.bat`

Option 2 (Command Line):
  python server.py

KEY V10 FEATURES & BUG FIXES
----------------------------
1. Universal Clock Synchronization (30.303 Hz):
   - Corrected CurrentServerTime anchor tick count formula:
     ServerGameTickCount = uint32(elapsed_ms * 30.30303 / 1000.0)
   - Eliminates the previous ~30x hyper-speed acceleration. Running speed, plane 
     speed, safe zone hint timer, and physics interpolation now match real time 1:1.

2. Waiting Lobby Countdown Timer:
   - Synchronizes UIModelMatch.m_MatchTime via CMD 1001 (PlayerStateSync).
   - Waiting island timer smoothly counts down from 35s to 00:00 before transitioning 
     to Bermuda.

3. Authentic NetworkAIPawn Bots:
   - Spawns bots using native CMD 103 (AIJoin) with PRI Tag 4 (AI_Bot).
   - Driven authoritatively by CMD 1004 (SyncAIMove).
   - Bots roam terrain, patrol waypoints, engage in combat, and automatically 
     play native leg running/walking animations. They never appear as teammates.

4. Bermuda Airline Flight & Safe Landing:
   - Plane flight clock resets cleanly upon first in-scene state report.
   - Players have the full 50-second flight path across Bermuda without premature 
     forced ejection into the ocean void.

5. Dynamic Bermuda Loot & Pickups:
   - Streams ground pickups continuously within a 900m player radius.
   - Fully synchronizes scene container items via CMD 115 and CMD 145.

6. Authoritative SafeZone Progression:
   - Safe zone start and end timestamps use millisecond scaling matching client 
     Il2Cpp SafeZone logic.
================================================================================
