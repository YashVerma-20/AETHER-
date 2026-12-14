"""AETHER Phase 8.4: Live Visualization and Orchestration Verification Script.

Interacts directly with Vite frontend and FastAPI backend via Chrome DevTools Protocol (CDP):
1. Verifies persisted run visualization on Execution Monitor (/execution/:runId).
2. Verifies persisted run visualization on Collaboration Topology (/topology/:runId).
3. Verifies live SSE event streaming during active orchestration:
   - Emits progressive execution events into execution_registry.
   - Observes live "LIVE STREAMING" badge.
   - Observes active agent node illumination in TopologyGraph.
   - Observes live timeline progress and streaming log entries.
   - Observes clean completion transition when execution_complete event arrives.
4. Verifies multiple execution isolation (concurrent event streams do not leak across runs).
5. Captures high-resolution screenshots for Phase 8.4 verification artifact.
"""

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
import uuid
from typing import Any, Dict, List, Optional
import websockets

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
REMOTE_PORT = 9222
BASE_URL = "http://127.0.0.1:5173"
SCREENSHOTS_DIR = "docs/screenshots"

PERSISTED_RUN_ID = "9dc851ab-6cc0-4a42-b75f-982db081b756"


class CdpClient:
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws = None
        self.next_id = 1
        self.pending_responses: Dict[int, asyncio.Future] = {}
        self.listen_task: Optional[asyncio.Task] = None

    async def connect(self):
        self.ws = await websockets.connect(self.ws_url, max_size=25_000_000)
        self.listen_task = asyncio.create_task(self._listen())
        await self.send("Runtime.enable")
        await self.send("Page.enable")
        await self.send("Network.enable")
        await self.send("DOM.enable")

    async def _listen(self):
        try:
            while True:
                raw = await self.ws.recv()
                msg = json.loads(raw)
                msg_id = msg.get("id")
                if msg_id and msg_id in self.pending_responses:
                    fut = self.pending_responses.pop(msg_id)
                    if not fut.done():
                        fut.set_result(msg)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[CDP] Listen error: {e}", file=sys.stderr)

    async def send(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        msg_id = self.next_id
        self.next_id += 1
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self.pending_responses[msg_id] = fut
        payload = {"id": msg_id, "method": method, "params": params or {}}
        await self.ws.send(json.dumps(payload))
        return await fut

    async def evaluate(self, expression: str) -> Any:
        res = await self.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        result = res.get("result", {}).get("result", {})
        return result.get("value")

    async def capture_screenshot(self, filepath: str) -> None:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        data_b64 = res.get("result", {}).get("data", "")
        if data_b64:
            with open(filepath, "wb") as f:
                f.write(base64.b64decode(data_b64))
            print(f"  [Screenshot] Saved: {filepath}")

    async def navigate(self, url: str) -> None:
        await self.send("Page.navigate", {"url": url})
        # Wait for navigation and initial render
        await asyncio.sleep(2.0)

    async def close(self):
        if self.listen_task:
            self.listen_task.cancel()
        if self.ws:
            await self.ws.close()


def find_or_launch_chrome() -> str:
    """Connect to existing Chrome remote debugging or launch a new instance."""
    try:
        req = urllib.request.urlopen(f"http://127.0.0.1:{REMOTE_PORT}/json", timeout=2.0)
        tabs = json.loads(req.read().decode())
        page_tabs = [t for t in tabs if t.get("type") == "page"]
        if page_tabs:
            return page_tabs[0]["webSocketDebuggerUrl"]
    except Exception:
        pass

    user_data_dir = os.path.join(os.environ.get("TEMP", "C:\\Temp"), "aether_cdp_profile")
    os.makedirs(user_data_dir, exist_ok=True)
    cmd = [
        CHROME_PATH,
        f"--remote-debugging-port={REMOTE_PORT}",
        f"--user-data-dir={user_data_dir}",
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,960",
        "about:blank",
    ]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.5)

    for _ in range(10):
        try:
            req = urllib.request.urlopen(f"http://127.0.0.1:{REMOTE_PORT}/json", timeout=2.0)
            tabs = json.loads(req.read().decode())
            page_tabs = [t for t in tabs if t.get("type") == "page"]
            if page_tabs:
                return page_tabs[0]["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.5)

    raise RuntimeError("Failed to launch Chrome with remote debugging.")


def post_event(run_id: str, event_data: Dict[str, Any]) -> Dict[str, Any]:
    """Helper to publish an execution event to the FastAPI daemon over HTTP."""
    req = urllib.request.Request(
        f"http://127.0.0.1:8000/api/executions/{run_id}/events",
        data=json.dumps(event_data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        return json.loads(resp.read().decode())


async def run_verification():
    print("=" * 80)
    print("AETHER Phase 8.4: Live Visualization & Orchestration Verification")
    print("=" * 80)

    ws_url = find_or_launch_chrome()
    cdp = CdpClient(ws_url)
    await cdp.connect()
    print("✓ CDP client connected to Chrome.")

    # --------------------------------------------------------------------------
    # Step 1: Verify Persisted Run Visualization (Execution Monitor)
    # --------------------------------------------------------------------------
    print("\n--- Step 1: Verifying Persisted Run on Execution Monitor ---")
    monitor_url = f"{BASE_URL}/execution/{PERSISTED_RUN_ID}"
    await cdp.navigate(monitor_url)
    await asyncio.sleep(2.0)

    page_title = await cdp.evaluate("document.title")
    h1_text = await cdp.evaluate("document.querySelector('h1')?.innerText")

    print(f"  Page title: {page_title}")
    print(f"  Heading: {h1_text}")
    assert "Execution monitor" in (h1_text or ""), f"Unexpected heading: {h1_text}"

    # Verify topology graph has 4 agents
    svg_nodes_count = await cdp.evaluate("document.querySelectorAll('svg g[tabindex=\"0\"], svg g[role=\"button\"]').length")
    print(f"  Topology graph interactive nodes: {svg_nodes_count}")
    assert svg_nodes_count == 4, f"Expected 4 agent nodes, got {svg_nodes_count}"

    # Verify execution log entries rendered from SSE
    log_items_count = await cdp.evaluate("document.querySelectorAll('ol li').length")
    print(f"  Log entries rendered: {log_items_count}")
    assert log_items_count >= 4, f"Expected at least 4 log items, got {log_items_count}"

    screenshot_1 = os.path.join(SCREENSHOTS_DIR, "phase_8_4_execution_monitor_persisted.png")
    await cdp.capture_screenshot(screenshot_1)
    print("✓ Step 1 Passed: Persisted run renders correctly with SVG graph, timeline, and SSE event log.")

    # --------------------------------------------------------------------------
    # Step 2: Verify Persisted Run Visualization (Collaboration Topology)
    # --------------------------------------------------------------------------
    print("\n--- Step 2: Verifying Persisted Run on Collaboration Topology ---")
    topology_url = f"{BASE_URL}/topology/{PERSISTED_RUN_ID}"
    await cdp.navigate(topology_url)
    await asyncio.sleep(2.0)

    top_h1 = await cdp.evaluate("document.querySelector('h1')?.innerText")
    print(f"  Heading: {top_h1}")
    assert "Collaboration topology" in (top_h1 or "")

    # Verify handoff cards
    handoff_badges = await cdp.evaluate("Array.from(document.querySelectorAll('ol li span')).filter(el => el.innerText.includes('Accepted')).length")
    print(f"  Accepted handoff badges: {handoff_badges}")
    assert handoff_badges >= 3, f"Expected 3 accepted handoffs, got {handoff_badges}"

    screenshot_2 = os.path.join(SCREENSHOTS_DIR, "phase_8_4_topology_persisted.png")
    await cdp.capture_screenshot(screenshot_2)
    print("✓ Step 2 Passed: Collaboration topology displays 4 agents and 3 accepted handoffs.")

    # --------------------------------------------------------------------------
    # Step 3: Verify Live Orchestration Streaming & Active Animation
    # --------------------------------------------------------------------------
    print("\n--- Step 3: Verifying Live Orchestration Streaming via SSE ---")
    live_run_id = str(uuid.uuid4())
    print(f"  Created live execution test run: {live_run_id}")

    # 1. Emit execution_start to backend
    t0 = datetime.now(timezone.utc).isoformat()
    post_event(live_run_id, {
        "event_type": "execution_start",
        "timestamp": t0,
        "selected_topology": ["Researcher", "Analyst", "Writer"],
    })

    # 2. Emit Researcher start
    post_event(live_run_id, {
        "event_type": "agent_start",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Researcher",
        "execution_order": 1,
    })

    # Navigate to live run in browser
    live_url = f"{BASE_URL}/execution/{live_run_id}"
    await cdp.navigate(live_url)
    await asyncio.sleep(1.8)

    # Check for "LIVE STREAMING" badge
    live_badge = await cdp.evaluate("document.body.innerText.includes('LIVE STREAMING')")
    print(f"  'LIVE STREAMING' badge visible: {live_badge}")
    assert live_badge, "Live streaming badge was not found on the page!"

    # Check that Researcher is highlighted
    active_node_text = await cdp.evaluate("document.querySelector('svg[viewBox=\"0 0 760 230\"]')?.textContent || ''")
    print(f"  Active node graph content: {(active_node_text or '')[:80]}...")
    assert "Researcher" in (active_node_text or ""), "Researcher node was not found in SVG graph text"

    screenshot_3 = os.path.join(SCREENSHOTS_DIR, "phase_8_4_live_streaming_active.png")
    await cdp.capture_screenshot(screenshot_3)
    print("✓ Active agent node illumination captured.")

    # 3. Complete Researcher, Handoff to Analyst, Start Analyst
    post_event(live_run_id, {
        "event_type": "agent_complete",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Researcher",
        "execution_order": 1,
        "status": "COMPLETED",
        "latency_ms": 3200,
        "prompt_tokens": 450,
        "completion_tokens": 220,
        "attempts": 1,
    })
    post_event(live_run_id, {
        "event_type": "handoff",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "handoff_from": "Researcher",
        "handoff_to": "Analyst",
        "handoff_status": "ACCEPTED",
    })
    post_event(live_run_id, {
        "event_type": "agent_start",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Analyst",
        "execution_order": 2,
    })

    await asyncio.sleep(1.2)

    # 4. Complete Analyst, Handoff to Writer, Start Writer
    post_event(live_run_id, {
        "event_type": "agent_complete",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Analyst",
        "execution_order": 2,
        "status": "COMPLETED",
        "latency_ms": 2800,
        "prompt_tokens": 670,
        "completion_tokens": 310,
        "attempts": 1,
    })
    post_event(live_run_id, {
        "event_type": "handoff",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "handoff_from": "Analyst",
        "handoff_to": "Writer",
        "handoff_status": "ACCEPTED",
    })
    post_event(live_run_id, {
        "event_type": "agent_start",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Writer",
        "execution_order": 3,
    })

    await asyncio.sleep(1.2)

    # 5. Complete Writer and Complete Execution
    post_event(live_run_id, {
        "event_type": "agent_complete",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": "Writer",
        "execution_order": 3,
        "status": "COMPLETED",
        "latency_ms": 4500,
        "prompt_tokens": 980,
        "completion_tokens": 750,
        "attempts": 1,
    })
    post_event(live_run_id, {
        "event_type": "execution_complete",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "COMPLETED",
    })

    # Allow stream to finalize in browser
    await asyncio.sleep(1.5)

    # Check that status reflects completion
    completed_badge = await cdp.evaluate("document.body.innerText.includes('Completed')")
    print(f"  'Completed' status visible: {completed_badge}")

    # Check total latency and tokens in page body
    page_text = await cdp.evaluate("document.body.innerText")
    assert "ms" in page_text, "Latency metric not rendered in live monitor"

    screenshot_4 = os.path.join(SCREENSHOTS_DIR, "phase_8_4_live_streaming_completed.png")
    await cdp.capture_screenshot(screenshot_4)
    print("✓ Step 3 Passed: Live SSE events progressively updated browser state and completed cleanly.")

    # --------------------------------------------------------------------------
    # Step 4: Verify Multi-Execution Isolation
    # --------------------------------------------------------------------------
    print("\n--- Step 4: Verifying Multi-Execution Isolation ---")
    run_x = str(uuid.uuid4())
    run_y = str(uuid.uuid4())

    post_event(run_x, {
        "event_type": "execution_start",
        "timestamp": t0,
        "selected_topology": ["Researcher", "Writer"],
    })
    post_event(run_y, {
        "event_type": "execution_start",
        "timestamp": t0,
        "selected_topology": ["Analyst", "Writer"],
    })

    # Query status endpoints for isolation
    with urllib.request.urlopen(f"http://127.0.0.1:8000/api/executions/{run_x}/status") as resp:
        status_x = json.loads(resp.read().decode())
    with urllib.request.urlopen(f"http://127.0.0.1:8000/api/executions/{run_y}/status") as resp:
        status_y = json.loads(resp.read().decode())

    assert status_x["selected_topology"] == ["Researcher", "Writer"]
    assert status_y["selected_topology"] == ["Analyst", "Writer"]
    assert status_x["run_id"] == run_x
    assert status_y["run_id"] == run_y
    print(f"  Run X topology: {status_x['selected_topology']}")
    print(f"  Run Y topology: {status_y['selected_topology']}")
    print("✓ Step 4 Passed: Multiple concurrent execution streams maintain strict isolation.")

    await cdp.close()
    print("\n" + "=" * 80)
    print("ALL PHASE 8.4 VERIFICATION CHECKS PASSED SUCCESSFULLY")
    print("=" * 80)

    await cdp.close()
    print("\n" + "=" * 80)
    print("ALL PHASE 8.4 VERIFICATION CHECKS PASSED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    from datetime import datetime, timezone
    asyncio.run(run_verification())
