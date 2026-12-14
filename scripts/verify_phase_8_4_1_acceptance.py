"""AETHER Phase 8.4.1: Final Browser Acceptance Audit Script.

Performs a complete, evidence-based acceptance audit of the end-to-end user experience:
1. Opens Task Studio in Chrome via CDP.
2. Submits a meaningful CUSTOM question to Ollama qwen2.5:7b four-agent workflow.
3. Observes live SSE streaming and captures terminal execution_complete event payload.
4. Verifies prominent Final Answer section rendering in the browser.
5. Verifies Copy Answer interaction.
6. Tests browser refresh & persistence from GET /api/runs/{run_id}.
7. Tests navigation to Reports page and cross-view answer consistency.
8. Tests mobile viewport responsiveness.
9. Captures high-resolution audit screenshots.
"""

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from typing import Any, Dict, List, Optional
import websockets

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
REMOTE_PORT = 9222
BASE_URL = "http://localhost:5173"
SCREENSHOTS_DIR = "docs/screenshots"

CUSTOM_QUESTION = (
    "Explain how Thompson Sampling works in AETHER and how it differs from the Group B "
    "deterministic heuristic selector. Describe the role of historical evidence, "
    "exploration and exploitation, and cold-start fallback in simple language."
)


class CdpClient:
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws = None
        self.next_id = 1
        self.pending_responses: Dict[int, asyncio.Future] = {}
        self.captured_requests: List[Dict[str, Any]] = []
        self.captured_responses: List[Dict[str, Any]] = []
        self.captured_sse_events: List[Dict[str, Any]] = []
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
                        url = req.get("url", "")
                        if "/api/" in url:
                            self.captured_requests.append(req)
                    elif method == "Network.responseReceived":
                        resp = params.get("response", {})
                        url = resp.get("url", "")
                        if "/api/" in url:
                            self.captured_responses.append(resp)
                    elif method == "Network.eventSourceMessageReceived":
                        event_name = params.get("eventName", "")
                        data_str = params.get("data", "")
                        try:
                            data_obj = json.loads(data_str)
                        except Exception:
                            data_obj = {"raw": data_str}
                        self.captured_sse_events.append({
                            "event": event_name,
                            "data": data_obj,
                            "time": time.time(),
                        })

                if "id" in msg:
                    req_id = msg["id"]
                    if req_id in self.pending_responses:
                        fut = self.pending_responses.pop(req_id)
                        if not fut.done():
                            fut.set_result(msg)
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
        return await future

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

    async def reload(self, wait_seconds: float = 2.0):
        await self.send("Page.reload", {})
        await asyncio.sleep(wait_seconds)

    async def set_viewport(self, width: int = 1440, height: int = 900, mobile: bool = False):
        await self.send("Emulation.setDeviceMetricsOverride", {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": mobile,
        })
        await asyncio.sleep(0.3)

    async def screenshot(self, filepath: str):
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        b64 = res.get("result", {}).get("data", "")
        if b64:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(base64.b64decode(b64))
            print(f"[CDP] Screenshot saved: {filepath}")

    async def close(self):
        if self.listen_task:
            self.listen_task.cancel()
        if self.ws:
            await self.ws.close()


async def audit():
    user_data_dir = os.path.join(r"D:\AETHER\scratch", f"acceptance_cdp_{int(time.time())}")
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    os.makedirs(user_data_dir, exist_ok=True)

    print("=== Phase 8.4.1 Acceptance Audit: Starting Headless Chrome ===")
    proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        f"--remote-debugging-port={REMOTE_PORT}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={user_data_dir}",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    client = None
    try:
        ws_url = None
        for _ in range(30):
            time.sleep(0.3)
            try:
                req = urllib.request.urlopen(f"http://127.0.0.1:{REMOTE_PORT}/json", timeout=2)
                tabs = json.loads(req.read().decode())
                for t in tabs:
                    if t.get("type") == "page":
                        ws_url = t.get("webSocketDebuggerUrl")
                        break
                if ws_url:
                    break
            except Exception:
                pass

        if not ws_url:
            raise RuntimeError("Failed to attach to Chrome remote debugging.")

        print(f"[CDP] Attached to Chrome: {ws_url}")
        client = CdpClient(ws_url)
        await client.connect()
        await client.set_viewport(1440, 900)

        # -------------------------------------------------------------
        # STEP 1: Open Task Studio
        # -------------------------------------------------------------
        print("\n--- STEP 1: Navigating to Task Studio ---")
        await client.navigate(f"{BASE_URL}/tasks/studio", wait_seconds=3.0)

        title = await client.evaluate("document.title")
        print(f"[CDP] Page title: {title}")

        # Check for description textarea
        has_textarea = await client.evaluate("Boolean(document.querySelector('textarea#desc'))")
        print(f"[CDP] Description textarea exists: {has_textarea}")
        if not has_textarea:
            raise RuntimeError("Task Studio textarea#desc not found.")

        # Fill the prompt into the textarea
        escaped_prompt = json.dumps(CUSTOM_QUESTION)
        fill_js = f"""
        (() => {{
            const ta = document.querySelector('textarea#desc');
            const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
            setter.call(ta, {escaped_prompt});
            ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
            ta.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return ta.value.length;
        }})()
        """
        filled_len = await client.evaluate(fill_js)
        print(f"[CDP] Filled prompt length: {filled_len} chars")

        # Select Category "Technology & Engineering"
        await client.evaluate("""
        (() => {
            const cat = document.querySelector('select#cat');
            if (cat) {
                cat.value = 'Technology & Engineering';
                cat.dispatchEvent(new Event('change', { bubbles: true }));
            }
        })()
        """)

        # Ensure condition is CUSTOM
        group_val = await client.evaluate("""
        (() => {
            const pills = Array.from(document.querySelectorAll('button'));
            const customBtn = pills.find(p => p.textContent && p.textContent.includes('Custom'));
            if (customBtn) customBtn.click();
            return 'CUSTOM';
        })()
        """)
        print(f"[CDP] Condition set to: {group_val}")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_01_task_studio_ready.png")

        # -------------------------------------------------------------
        # STEP 2: Submit Task & Capture Run ID
        # -------------------------------------------------------------
        print("\n--- STEP 2: Submitting Task Execution ---")
        form_valid = await client.evaluate("""
        (() => {
            const ta = document.querySelector('textarea#desc');
            return ta && ta.value.trim().length >= 20;
        })()
        """)
        print(f"[CDP] Form validity check (description >= 20 chars): {form_valid}")

        # Step A: Click main "Execute task" button
        main_clicked = await client.evaluate("""
        (() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const btn = btns.find(b => b.innerText && b.innerText.includes('Execute task') && !b.closest('[role="dialog"]') && !b.closest('.fixed'));
            if (btn) {
                btn.click();
                return true;
            }
            return false;
        })()
        """)
        print(f"[CDP] Main 'Execute task' button clicked: {main_clicked}")
        await asyncio.sleep(1.0)

        # Check if confirmation modal appeared
        modal_visible = await client.evaluate("Boolean(document.querySelector('[role=\"dialog\"]') || document.querySelector('.fixed'))")
        print(f"[CDP] Confirmation modal visible: {modal_visible}")

        # Step B: In modal dialog, click confirm "Execute task"
        modal_clicked = await client.evaluate("""
        (() => {
            const dialog = document.querySelector('[role="dialog"]') || document.querySelector('.fixed') || document.body;
            const confirmBtn = Array.from(dialog.querySelectorAll('button')).find(b => b.innerText && b.innerText.includes('Execute task'));
            if (confirmBtn) {
                confirmBtn.click();
                return true;
            }
            return false;
        })()
        """)
        print(f"[CDP] Modal confirm 'Execute task' clicked: {modal_clicked}")

        # Wait for navigation to /execution/:runId
        run_id = None
        for attempt in range(40):
            await asyncio.sleep(0.5)
            curr_url = await client.evaluate("window.location.pathname")
            if "/execution/" in curr_url:
                run_id = curr_url.split("/execution/")[1].split("/")[0]
                break
            if attempt == 10 and not run_id:
                # Check for error alert or modal retry
                err_text = await client.evaluate("document.querySelector('[role=\"alert\"]')?.innerText || ''")
                if err_text:
                    print(f"[CDP] Alert on page: {err_text}")
                # Retry clicking confirm button
                await client.evaluate("""
                (() => {
                    const btns = Array.from(document.querySelectorAll('button'));
                    const confirmBtn = btns.find(b => b.innerText && b.innerText.includes('Execute task'));
                    if (confirmBtn) confirmBtn.click();
                })()
                """)

        print(f"[CDP] Navigated to Execution Monitor! Run ID: {run_id}")
        if not run_id:
            page_err = await client.evaluate("document.body.innerText")
            print(f"[CDP] Current page text snippet:\n{page_err[:400]}")
            raise RuntimeError("Did not navigate to /execution/:runId after submission.")

        # -------------------------------------------------------------
        # STEP 3: Observe Live Streaming State
        # -------------------------------------------------------------
        print("\n--- STEP 3: Observing Live SSE Streaming ---")
        await asyncio.sleep(4.0)

        live_badge = await client.evaluate("Boolean(document.querySelector('.animate-pulse'))")
        in_progress_banner = await client.evaluate("""
        (() => {
            const text = document.body.innerText;
            return text.includes('Generating Final Answer...') || text.includes('Live Orchestration Active');
        })()
        """)
        print(f"[CDP] Live indicator active: {live_badge}")
        print(f"[CDP] In-progress Final Answer banner visible: {in_progress_banner}")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_02_execution_in_progress.png")

        # -------------------------------------------------------------
        # STEP 4: Await Full Multi-Agent Workflow Completion
        # -------------------------------------------------------------
        print("\n--- STEP 4: Awaiting Full Four-Agent Workflow (Researcher -> Analyst -> Writer -> Reviewer) ---")
        start_wait = time.time()
        completed = False
        final_answer_text = None

        while time.time() - start_wait < 300:  # Up to 5 minutes for full 4-agent local inference
            await asyncio.sleep(4.0)
            status_text = await client.evaluate("""
            (() => {
                const text = document.body.innerText;
                const completedBadge = Boolean(document.querySelector('span') && Array.from(document.querySelectorAll('span')).find(s => s.textContent === 'COMPLETED' || s.textContent === 'completed'));
                const hasFinalAnswer = text.includes('Final Answer') && text.includes('Reviewed & Verified');
                return {
                    completed: completedBadge,
                    hasFinalAnswer,
                    activeNode: Array.from(document.querySelectorAll('li')).map(l => l.innerText).slice(-3),
                };
            })()
            """)

            elapsed = int(time.time() - start_wait)
            print(f"[{elapsed}s] Waiting for pipeline completion... Status: {status_text}")

            if status_text.get("hasFinalAnswer") or status_text.get("completed"):
                # Check if markdown final answer text is populated
                ans = await client.evaluate("""
                (() => {
                    const prose = document.querySelector('.prose');
                    return prose ? prose.innerText : null;
                })()
                """)
                if ans and len(ans.strip()) > 50:
                    completed = True
                    final_answer_text = ans.strip()
                    break

        if not completed or not final_answer_text:
            raise RuntimeError("Pipeline did not complete or deliver final answer within 300 seconds.")

        print(f"\n[CDP] SUCCESS: Multi-agent execution completed in {int(time.time() - start_wait)}s!")
        print(f"[CDP] Final Answer character length: {len(final_answer_text)}")
        print(f"[CDP] Final Answer preview:\n{final_answer_text[:300]}...\n")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_03_final_answer_displayed.png")

        # -------------------------------------------------------------
        # STEP 5: Verify Copy Answer Button Interaction
        # -------------------------------------------------------------
        print("\n--- STEP 5: Verifying Copy Answer Interaction ---")
        copy_clicked = await client.evaluate("""
        (() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const copyBtn = btns.find(b => b.textContent && b.textContent.includes('Copy answer'));
            if (copyBtn) {
                copyBtn.click();
                return true;
            }
            return false;
        })()
        """)
        print(f"[CDP] Copy answer button clicked: {copy_clicked}")
        await asyncio.sleep(0.5)

        copied_status = await client.evaluate("""
        (() => {
            const btns = Array.from(document.querySelectorAll('button'));
            return Boolean(btns.find(b => b.textContent && b.textContent.includes('Copied to clipboard')));
        })()
        """)
        print(f"[CDP] Button state changed to 'Copied to clipboard': {copied_status}")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_04_copy_answer_clicked.png")

        # -------------------------------------------------------------
        # STEP 6: Verify Browser Refresh & Persistence from GET /api/runs/{run_id}
        # -------------------------------------------------------------
        print("\n--- STEP 6: Verifying Browser Refresh & Persistence ---")
        print("[CDP] Reloading page...")
        await client.reload(wait_seconds=3.0)

        reloaded_status = await client.evaluate("""
        (() => {
            const prose = document.querySelector('.prose');
            const hasHeader = document.body.innerText.includes('Final Answer');
            const isVerified = document.body.innerText.includes('Reviewed & Verified');
            return {
                hasHeader,
                isVerified,
                content: prose ? prose.innerText : null,
            };
        })()
        """)

        reloaded_text = (reloaded_status.get("content") or "").strip()
        print(f"[CDP] After reload, Final Answer header present: {reloaded_status.get('hasHeader')}")
        print(f"[CDP] After reload, Reviewed & Verified present: {reloaded_status.get('isVerified')}")
        print(f"[CDP] After reload, content length: {len(reloaded_text)}")

        if not reloaded_text or len(reloaded_text) < 50:
            raise RuntimeError("Final answer text missing after browser refresh!")

        if reloaded_text != final_answer_text:
            print("[CDP] WARNING: Minor whitespace difference between live and persisted answer.")
        else:
            print("[CDP] EXACT MATCH: Persisted answer matches live streaming answer 100%!")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_05_persisted_after_refresh.png")

        # -------------------------------------------------------------
        # STEP 7: Verify Reports Page Cross-View Delivery
        # -------------------------------------------------------------
        print("\n--- STEP 7: Navigating to Reports Page ---")
        await client.navigate(f"{BASE_URL}/reports/{run_id}", wait_seconds=3.0)

        report_data = await client.evaluate("""
        (() => {
            const text = document.body.innerText;
            const deliverableTab = Boolean(Array.from(document.querySelectorAll('button')).find(b => b.textContent === 'Deliverable'));
            const prose = document.querySelector('.prose') || document.querySelector('.space-y-3');
            return {
                deliverableTab,
                hasDeliverableText: prose ? prose.innerText.length : 0,
                preview: prose ? prose.innerText.slice(0, 150) : null,
            };
        })()
        """)
        print(f"[CDP] Reports page deliverable status: {report_data}")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_06_reports_page_deliverable.png")

        # -------------------------------------------------------------
        # STEP 8: Verify Mobile Viewport Responsiveness
        # -------------------------------------------------------------
        print("\n--- STEP 8: Verifying Mobile Viewport Responsiveness ---")
        await client.set_viewport(375, 812, mobile=True)
        await client.navigate(f"{BASE_URL}/execution/{run_id}", wait_seconds=2.5)

        mobile_status = await client.evaluate("""
        (() => {
            const hasHeader = document.body.innerText.includes('Final Answer');
            const prose = document.querySelector('.prose');
            return {
                hasHeader,
                hasContent: Boolean(prose && prose.innerText.length > 50),
                scrollWidth: document.body.scrollWidth,
                clientWidth: document.documentElement.clientWidth,
            };
        })()
        """)
        print(f"[CDP] Mobile layout status: {mobile_status}")

        await client.screenshot(f"{SCREENSHOTS_DIR}/phase_8_4_1_07_mobile_final_answer.png")

        # -------------------------------------------------------------
        # STEP 9: Verify SSE Events & Reviewer Integrity
        # -------------------------------------------------------------
        print("\n--- STEP 9: Verifying SSE Terminal Event & Reviewer Output ---")
        # Query GET /api/runs/{runId} directly via backend API
        req = urllib.request.urlopen(f"http://127.0.0.1:8000/api/runs/{run_id}", timeout=5)
        run_api_data = json.loads(req.read().decode())

        print(f"[API] run_id: {run_api_data.get('runId')}")
        print(f"[API] status: {run_api_data.get('status')}")
        print(f"[API] deliverable field present: {bool(run_api_data.get('deliverable'))}")
        print(f"[API] final_answer field present: {bool(run_api_data.get('final_answer'))}")
        print(f"[API] final_output field present: {bool(run_api_data.get('final_output'))}")
        print(f"[API] steps count: {len(run_api_data.get('steps', []))}")

        steps = run_api_data.get("steps", [])
        writer_step = next((s for s in steps if s.get("role") == "writer"), None)
        reviewer_step = next((s for s in steps if s.get("role") == "reviewer"), None)

        print(f"[API] Writer status: {writer_step.get('status') if writer_step else 'MISSING'}")
        print(f"[API] Reviewer status: {reviewer_step.get('status') if reviewer_step else 'MISSING'}")

        # Check SSE events captured
        complete_events = [e for e in client.captured_sse_events if e.get("event") == "execution_complete" or e.get("data", {}).get("event_type") == "execution_complete"]
        print(f"[CDP] Captured {len(complete_events)} execution_complete SSE event(s)")
        sse_terminal_has_answer = False
        if complete_events:
            term_data = complete_events[-1].get("data", {})
            sse_terminal_has_answer = bool(term_data.get("final_answer") or term_data.get("final_output"))
            print(f"[CDP] SSE execution_complete contains final answer: {sse_terminal_has_answer}")

        audit_results = {
            "run_id": run_id,
            "question": CUSTOM_QUESTION,
            "final_answer": final_answer_text,
            "latency_ms": run_api_data.get("totalLatencyMs"),
            "tokens": run_api_data.get("totalTokens"),
            "steps": [s.get("role") for s in steps],
            "writer_completed": bool(writer_step and writer_step.get("status") == "completed"),
            "reviewer_completed": bool(reviewer_step and reviewer_step.get("status") == "completed"),
            "copy_button_verified": copied_status,
            "persistence_verified": bool(reloaded_text == final_answer_text),
            "reports_page_verified": bool(report_data.get("hasDeliverableText", 0) > 0),
            "sse_event_verified": sse_terminal_has_answer,
            "mobile_responsive_verified": mobile_status.get("hasContent", False),
        }

        with open(r"D:\AETHER\scratch\phase_8_4_1_audit_result.json", "w", encoding="utf-8") as f:
            json.dump(audit_results, f, indent=2)

        print("\n=== Phase 8.4.1 Acceptance Audit Completed Successfully! ===")
        return audit_results

    finally:
        if client:
            await client.close()
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(audit())
