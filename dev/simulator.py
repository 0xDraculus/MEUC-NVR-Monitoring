"""In-process fixture transport. No listener, no outgoing network."""

import asyncio
from datetime import UTC, datetime, timedelta

import httpx

from app.hik.transport import NS, decode, field


def transport_for(ip):
    last = int(ip.split(".")[-1])

    async def reply(req):
        if last == 2:
            raise httpx.ConnectError("simulation")
        if last == 3:
            raise httpx.ReadTimeout("simulation")
        if "authorization" not in req.headers or last == 4:
            return httpx.Response(
                401,
                headers={
                    "WWW-Authenticate": 'Digest realm="ISAPI", nonce="fixture", qop="auth", algorithm=MD5'
                },
            )
        path = req.url.path.removeprefix("/ISAPI/")
        if last == 5 and path != "System/deviceInfo":
            return httpx.Response(403)
        if last == 6 and path.endswith("Storage"):
            return httpx.Response(200, content=b"<broken")
        if last == 7:
            await asyncio.sleep(0.4)

        def xml(tag, body):
            return httpx.Response(
                200,
                content=f'<{tag} xmlns="{NS}" version="2.0">{body}</{tag}>'.encode(),
            )

        end = datetime.now(UTC).replace(microsecond=0)
        if path == "System/deviceInfo":
            return xml(
                "DeviceInfo",
                f"<deviceName>SIMULATOR {last}</deviceName><model>Demo NVR</model><serialNumber>SIM-{last}</serialNumber><firmwareVersion>Fixture 1</firmwareVersion>",
            )
        if path == "System/capabilities":
            return xml("DeviceCap", "<SystemCap/>")
        if path == "System/status":
            return xml(
                "DeviceStatus",
                f"<deviceUpTime>2904</deviceUpTime><currentDeviceTime>{end.isoformat()}</currentDeviceTime>",
            )
        if path == "ContentMgmt/Storage":
            disks = ""
            for i in (1, 2):
                code = "smartFailed" if last == 8 and i == 2 else "ok"
                free = 110000 if last == 9 else 2700000 - last * 7791
                disks += f"<hdd><id>{i}</id><hddName>Drive {i}</hddName><hddType>SATA</hddType><property>RW</property><capacity>6000000</capacity><freeSpace>{free}</freeSpace><status>{code}</status><group>1</group></hdd>"
            return xml(
                "storage", f"<workMode>group</workMode><hddList>{disks}</hddList>"
            )
        if path.endswith("channels"):
            return xml(
                "InputProxyChannelList",
                "".join(
                    f"<InputProxyChannel><id>{i}</id><name>Camera {i}</name><sourceInputPortDescriptor><ipAddress>192.168.5.{i}</ipAddress></sourceInputPortDescriptor></InputProxyChannel>"
                    for i in range(1, 5)
                ),
            )
        if path.endswith("channels/status"):
            return xml(
                "InputProxyChannelStatusList",
                "".join(
                    f"<InputProxyChannelStatus><id>{i}</id><online>{str(last != 8 or i != 3).lower()}</online></InputProxyChannelStatus>"
                    for i in range(1, 5)
                ),
            )
        if path.endswith("tracks"):
            return xml(
                "TrackList",
                "".join(
                    f"<Track><id>{i}01</id><LoopEnable>true</LoopEnable><SourceDescriptor><SrcChannel>{i}</SrcChannel></SourceDescriptor><Description>contentType=video,codecType=H264,resolution=1920x1080,bitrate=4000 kbps</Description></Track>"
                    for i in range(1, 5)
                ),
            )
        if path == "ContentMgmt/search":
            track = field(
                decode(req.content, "CMSearchDescription"), "trackIDList/trackID"
            )
            when = end - timedelta(hours=2) if last == 8 and track == "301" else end
            start = end - timedelta(days=12 if last == 9 else 35)
            return xml(
                "CMSearchResult",
                f"<responseStatus>true</responseStatus><responseStatusStrg>OK</responseStatusStrg><numOfMatches>1</numOfMatches><matchList><searchMatchItem><trackID>{track}</trackID><timeSpan><startTime>{start.isoformat()}</startTime><endTime>{when.isoformat()}</endTime></timeSpan></searchMatchItem></matchList>",
            )
        return httpx.Response(404)

    return httpx.MockTransport(reply)
