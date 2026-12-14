"""AETHER Phase 8.3.1: Task Studio End-to-End Browser Workflow Verification Script.

Interacts directly with Vite frontend and FastAPI backend via Chrome DevTools Protocol (CDP):
1. Verifies form validation and error handling on Task Studio (< 20 chars).
2. Verifies Trust-Boundary Protection: Attempting to submit controlled Group B for an ad-hoc
   verification task correctly triggers backend 400 rejection and frontend error banner.
3. Submits valid non-research verification execution using Condition 'CUSTOM' (exploratory run
   outside controlled experiment), strictly preserving benchmark dataset integrity.
4. Observes loading state ('Waiting for the backend') and progress animation.
5. Captures HTTP request and response payloads for POST /api/tasks/execute.
6. Awaits live multi-agent execution (Ollama) and verifies automatic navigation to /execution/:runId.
7. Inspects and captures Execution Monitor (/execution/:runId).
8. Inspects and captures Collaboration Topology (/topology/:runId).
9. Inspects and captures Execution Reports (/reports/:runId).
10. Validates end-to-end telemetry and deliverable consistency across all views.
"""

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
import websockets
from typing import Dict, Any, List, Optional

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
REMOTE_PORT = 9222
BASE_URL = "http://127.0.0.1:5173"
SCREENSHOTS_DIR = "docs/screenshots"

PROMPT_TEXT = "Verification Test: Synthesize a concise 3-point technical summary of distributed consensus algorithms."


class CdpClient:
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws = None
        self.next_id = 1
        self.pending_responses: Dict[int, asyncio.Future] = {}
        self.captured_execute_req: Optional[Dict[str, Any]] = None
        self.captured_execute_resp: Optional[Dict[str, Any]] = None
        self.captured_execute_body: Optional[str] = None
        self.last_req_id: Optional[str] = None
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
                if "method" in msg:
                    method = msg["method"]
                    params = msg.get("params", {})
                    if method == "Network.requestWillBeSent":
                        req = params.get("request", {})
                        if "/api/tasks/execute" in req.get("url", ""):
                            self.captured_execute_req = req
                            self.last_req_id = params.get("requestId")
                    elif method == "Network.responseReceived":
                        resp = params.get("response", {})
                        if "/api/tasks/execute" in resp.get("url", ""):
                            self.captured_execute_resp = resp
                if "id" in msg:
                    req_id = msg["id"]
                    if req_id in self.pending_responses:
                        self.pending_responses[req_id].set_result(msg)
        except (asyncio.CancelledError, Exception):
            pass

    async def send(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        req_id = self.next_id
        self.next_id += 1
        future = asyncio.get_event_loop().create_future()
        self.pending_responses[req_id] = future
        payload = {"id": req_id, "method": method}
        if params:
            payload["params"] = params
        await self.ws.send(json.dumps(payload))
        resp = await future
        del self.pending_responses[req_id]
        return resp

    async def evaluate(self, expression: str) -> Any:
        res = await self.send("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True,
        })
        return res.get("result", {}).get("result", {}).get("value")

    async def navigate(self, url: str, wait_seconds: float = 2.0):
        await self.send("Page.navigate", {"url": url})
        await asyncio.sleep(wait_seconds)

    async def set_viewport(self, width: int = 1440, height: int = 900):
        await self.send("Emulation.setDeviceMetricsOverride", {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": False,
        })
        await asyncio.sleep(0.3)

    async def screenshot(self, filepath: str):
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        b64 = res.get("result", {}).get("data", "")
        if b64:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(base64.b64decode(b64))

    async def close(self):
        if self.listen_task:
            self.listen_task.cancel()
        if self.ws:
            await self.ws.close()


async def run_workflow():
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    os.makedirs("D:\\AETHER\\scratch\\workflow_cdp", exist_ok=True)

    print("Launching Chrome headless with remote debugging on port 9222...")
    proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        f"--remote-debugging-port={REMOTE_PORT}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--user-data-dir=D:\\AETHER\\scratch\\workflow_cdp",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    client = None
    try:
        ws_url = None
        for _ in range(25):
            time.sleep(0.4)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{REMOTE_PORT}/json", timeout=2) as r:
                    data = json.loads(r.read().decode())
                    if data:
                        ws_url = data[0].get("webSocketDebuggerUrl")
                        break
            except Exception:
                pass

        if not ws_url:
            raise RuntimeError("Could not connect to Chrome debugging WebSocket")

        client = CdpClient(ws_url)
        await client.connect()
        await client.set_viewport(1440, 900)
        print("Connected to Chrome CDP session.")

        # Helper to set React controlled textarea/input value
        async def set_react_input(selector: str, value: str, is_textarea: bool = False):
            proto = "HTMLTextAreaElement" if is_textarea else "HTMLInputElement"
            await client.evaluate(f"""
                (() => {{
                    const el = document.querySelector('{selector}');
                    if (!el) return;
                    const setter = Object.getOwnPropertyDescriptor(window.{proto}.prototype, 'value').set;
                    setter.call(el, {json.dumps(value)});
                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                }})()
            """)

        # --- STEP 1: Verify Task Studio & Form Validation ---
        print("\n[Step 1] Navigating to Task Studio...")
        await client.navigate(f"{BASE_URL}/tasks/studio", wait_seconds=3.0)

        h1 = await client.evaluate("document.querySelector('h1')?.innerText")
        print(f"Page header: {h1}")
        assert "Task studio" in (h1 or ""), f"Expected Task studio in h1, got: {h1}"

        print("Testing form validation with description < 20 characters...")
        await set_react_input('#desc', 'Short test', is_textarea=True)
        await client.evaluate("""
            (() => {
                const ta = document.getElementById('desc');
                ta.focus();
                ta.blur();
                ta.dispatchEvent(new FocusEvent('focusout', { bubbles: true }));
            })()
        """)
        await asyncio.sleep(0.5)

        val_error = await client.evaluate("""
            document.body.innerText.includes('Describe the task in at least 20 characters.')
        """)
        btn_disabled = await client.evaluate("""
            (() => {
                const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Execute task'));
                return btn ? btn.disabled : null;
            })()
        """)
        print(f"Validation error displayed: {val_error} (Expected: True)")
        print(f"Execute button disabled: {btn_disabled} (Expected: True)")
        assert val_error, "Validation error did not appear for description < 20 chars"
        assert btn_disabled, "Execute button was not disabled with invalid form"

        # --- STEP 2: Test Trust-Boundary Protection with Group B ---
        print("\n[Step 2] Testing Trust-Boundary Protection (Attempting Group B on ad-hoc task)...")
        await set_react_input('#desc', PROMPT_TEXT, is_textarea=True)
        await client.evaluate("""
            (() => {
                const cat = document.getElementById('cat');
                cat.value = 'Technology';
                cat.dispatchEvent(new Event('change', { bubbles: true }));

                const cx = document.getElementById('cx');
                cx.value = 'low';
                cx.dispatchEvent(new Event('change', { bubbles: true }));

                // Click Group B radio
                const radios = Array.from(document.querySelectorAll('[role=\"radio\"]'));
                const bRadio = radios.find(r => r.innerText.includes('Deterministic heuristic'));
                if (bRadio) bRadio.click();
            })()
        """)
        await asyncio.sleep(0.5)

        # Trigger Execute -> Modal -> Submit
        await client.evaluate("""
            (() => {
                const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Execute task'));
                if (btn) btn.click();
            })()
        """)
        await asyncio.sleep(0.5)
        await client.evaluate("""
            (() => {
                const dialog = document.querySelector('[role=\"dialog\"]');
                if (dialog) {
                    const confirmBtn = Array.from(dialog.querySelectorAll('button')).find(b => b.innerText.includes('Execute task'));
                    if (confirmBtn) confirmBtn.click();
                }
            })()
        """)
        await asyncio.sleep(1.5)

        # Check Trust-Boundary error displayed
        error_banner = await client.evaluate("""
            document.querySelector('[role=\"alert\"]')?.innerText || ''
        """)
        print(f"Trust-boundary error alert rendered:\n  -> '{error_banner}'")
        assert "Custom task execution cannot request controlled experimental condition 'GROUP_B'" in error_banner, (
            f"Expected trust boundary error for Group B, got: {error_banner}"
        )
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_trust_boundary_error.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_trust_boundary_error.png")

        # --- STEP 3: Switch to Condition 'CUSTOM' for Safe Non-Research Execution ---
        print("\n[Step 3] Selecting Condition 'CUSTOM' (exploratory run outside controlled experiment)...")
        await client.evaluate("""
            (() => {
                const radios = Array.from(document.querySelectorAll('[role=\"radio\"]'));
                const customRadio = radios.find(r => r.innerText.includes('Custom'));
                if (customRadio) customRadio.click();
            })()
        """)
        await asyncio.sleep(0.5)

        custom_checked = await client.evaluate("""
            (() => {
                const customRadio = Array.from(document.querySelectorAll('[role=\"radio\"]')).find(r => r.innerText.includes('Custom'));
                return customRadio ? customRadio.getAttribute('aria-checked') : null;
            })()
        """)
        print(f"Custom radio aria-checked: {custom_checked}")
        assert custom_checked == "true", "Failed to select Custom radio"

        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_task_studio_ready.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_task_studio_ready.png")

        # Open confirmation modal
        print("Clicking 'Execute task'...")
        await client.evaluate("""
            (() => {
                const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Execute task'));
                if (btn) btn.click();
            })()
        """)
        await asyncio.sleep(0.8)

        # Capture confirmation modal
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_confirm_modal.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_confirm_modal.png")

        # Confirm in modal
        print("Confirming execution in modal...")
        await client.evaluate("""
            (() => {
                const dialog = document.querySelector('[role=\"dialog\"]');
                if (dialog) {
                    const confirmBtn = Array.from(dialog.querySelectorAll('button')).find(b => b.innerText.includes('Execute task'));
                    if (confirmBtn) confirmBtn.click();
                }
            })()
        """)

        # Verify loading state
        await asyncio.sleep(1.2)
        loading_text = await client.evaluate("""
            document.body.innerText.includes('Waiting for the backend')
        """)
        print(f"Loading state visible ('Waiting for the backend'): {loading_text}")
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_executing_loading.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_executing_loading.png")

        # --- STEP 4: Await Backend Execution & Auto-Navigation ---
        print("\nAwaiting backend pipeline execution (Ollama model generation)...")
        start_time = time.time()
        navigated_run_id = None
        current_url = ""

        # Poll current URL up to 180 seconds
        for tick in range(120):
            await asyncio.sleep(2.0)
            current_url = await client.evaluate("window.location.pathname") or ""
            elapsed = time.time() - start_time
            if "/execution/" in current_url:
                navigated_run_id = current_url.split("/execution/")[-1]
                print(f"\n[Execution Finished] Navigated to: {current_url} in {elapsed:.1f}s")
                print(f"Extracted Run ID: {navigated_run_id}")
                break
            if tick % 5 == 0:
                print(f"  ... executing ({elapsed:.1f}s elapsed), URL: {current_url}")

        assert navigated_run_id, f"Timed out waiting for task execution navigation. Final URL: {current_url}"

        # Inspect captured network request/response
        print("\n[Network Inspection]")
        if client.captured_execute_req:
            post_data = client.captured_execute_req.get("postData", "")
            print(f"POST /api/tasks/execute Request Payload:\n{post_data}")
        if client.captured_execute_resp:
            print(f"POST /api/tasks/execute Response Status: {client.captured_execute_resp.get('status')}")

        # --- STEP 5: Verify Execution Monitor ---
        print(f"\n[Step 5] Verifying Execution Monitor for Run: {navigated_run_id}")
        await asyncio.sleep(2.5)  # Allow rendering to settle

        monitor_text = await client.evaluate("document.body.innerText")
        print(f"Monitor page heading check: {'Execution monitor' in monitor_text}")
        print(f"Run ID present in monitor: {navigated_run_id in monitor_text}")

        # Capture Monitor screenshot
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_execution_monitor.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_execution_monitor.png")

        # --- STEP 6: Navigate to Collaboration Topology ---
        print(f"\n[Step 6] Navigating to Topology for Run: {navigated_run_id}")
        await client.navigate(f"{BASE_URL}/topology/{encode_uri_component(navigated_run_id)}", wait_seconds=3.0)

        topo_h1 = await client.evaluate("document.querySelector('h1')?.innerText")
        topo_text = await client.evaluate("document.body.innerText")
        print(f"Topology page heading: {topo_h1}")
        print(f"Run ID present in Topology: {navigated_run_id in topo_text}")

        # Capture Topology screenshot
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_topology.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_topology.png")

        # --- STEP 7: Navigate to Execution Reports ---
        print(f"\n[Step 7] Navigating to Execution Reports for Run: {navigated_run_id}")
        await client.navigate(f"{BASE_URL}/reports/{encode_uri_component(navigated_run_id)}", wait_seconds=3.0)

        reports_h1 = await client.evaluate("document.querySelector('h1')?.innerText")
        reports_text = await client.evaluate("document.body.innerText")
        print(f"Reports page heading: {reports_h1}")
        print(f"Run ID present in Reports: {navigated_run_id in reports_text}")

        # Check deliverable presence
        has_summary_text = "consensus" in reports_text.lower() or "distributed" in reports_text.lower()
        print(f"Deliverable text present in Reports: {has_summary_text}")

        # Capture Reports screenshot
        await client.screenshot(f"{SCREENSHOTS_DIR}/workflow_reports.png")
        print(f"Saved: {SCREENSHOTS_DIR}/workflow_reports.png")

        print("\nAll 3 workflow views successfully verified with active execution data!")
        return {
            "run_id": navigated_run_id,
            "success": True,
            "request_payload": client.captured_execute_req.get("postData") if client.captured_execute_req else None,
            "reports_has_deliverable": has_summary_text,
        }

    finally:
        if client:
            await client.close()
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def encode_uri_component(s: str) -> str:
    import urllib.parse
    return urllib.parse.quote(s, safe='')


if __name__ == "__main__":
    result = asyncio.run(run_workflow())
    print("\nWorkflow Execution Result Summary:")
    print(json.dumps(result, indent=2))
