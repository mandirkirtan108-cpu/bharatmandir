
 import logging
 import os
 import time
+import httpx
 from datetime import datetime
 import pytz
-from services.openrouter_service import api_key, chat, content
 
 router = APIRouter(prefix="/api/spiritual", tags=["Spiritual Chat"])
 logger = logging.getLogger(__name__)
-OPENROUTER_MODEL = os.getenv(
-    "OPENROUTER_AI_GUIDE_MODEL",
-    "~google/gemini-flash-latest",
-)
+OPENAI_MODEL = os.getenv("OPENAI_AI_GUIDE_MODEL", "gpt-4o-mini")
+OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
 
 # ──────────────────────────────────────────────
 # System Prompt — Language-aware, structured
@@ -118,56 +116,50 @@
     Responds in the same language as the user's message.
     Maintains conversation history for multi-turn context.
     """
-    if not api_key():
-        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY not configured")
+    key = os.getenv("OPENAI_API_KEY", "").strip()
+    if not key:
+        raise HTTPException(status_code=503, detail="OpenAI is not configured")
 
     # Build messages list from history + current message
-    messages = [{"role": m.role, "content": m.content} for m in (req.history or [])]
+    messages = [
+        {"role": m.role, "content": m.content}
+        for m in (req.history or [])
+        if m.role in {"user", "assistant"}
+    ]
     messages.append({"role": "user", "content": req.message})
 
     start = time.time()
     try:
-        response = chat(
-            model=OPENROUTER_MODEL,
-            messages=[{"role": "system", "content": get_system_prompt()}, *messages],
-            max_tokens=2048,
-            reasoning={"effort": "none"},
+        response = httpx.post(
+            OPENAI_CHAT_URL,
+            headers={"Authorization": f"Bearer {key}"},
+            json={
+                "model": OPENAI_MODEL,
+                "messages": [
+                    {"role": "system", "content": get_system_prompt()},
+                    *messages,
+                ],
+                "max_completion_tokens": 2048,
+            },
+            timeout=60,
         )
-    except Exception as e:
-        logger.exception(
-            "OpenRouter spiritual chat failed (model=%s): %s",
-            OPENROUTER_MODEL,
-            e,
-        )
-        raise HTTPException(status_code=502, detail=f"OpenRouter API error: {str(e)}")
+        response.raise_for_status()
+        result = response.json()
+    except (httpx.HTTPError, ValueError):
+        logger.exception("OpenAI spiritual chat failed (model=%s)", OPENAI_MODEL)
+        raise HTTPException(status_code=502, detail="Spiritual guide is temporarily unavailable")
 
     elapsed_ms = int((time.time() - start) * 1000)
-    reply = content(response)
+    choices = result.get("choices") or []
+    reply = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
     if not reply:
-        choice = (response.get("choices") or [{}])[0]
-        message = choice.get("message") or {}
-        logger.error(
-            "OpenRouter returned empty content (model=%s, finish_reason=%s, "
-            "native_finish_reason=%s, message_keys=%s, usage=%s)",
-            response.get("model", OPENROUTER_MODEL),
-            choice.get("finish_reason"),
-            choice.get("native_finish_reason"),
-            sorted(message.keys()),
-            response.get("usage"),
-        )
-        raise HTTPException(
-            status_code=502,
-            detail=(
-                "OpenRouter returned an empty response "
-                f"(model={response.get('model', OPENROUTER_MODEL)}, "
-                f"finish_reason={choice.get('finish_reason')})"
-            ),
-        )
+        logger.error("OpenAI returned empty content (model=%s)", OPENAI_MODEL)
+        raise HTTPException(status_code=502, detail="Spiritual guide returned no answer")
 
     return ChatResponse(
         reply=reply,
         response_time_ms=elapsed_ms,
-        model=response.get("model", OPENROUTER_MODEL),
+        model=result.get("model", OPENAI_MODEL),
     )
 
 
@@ -175,8 +167,8 @@
 def spiritual_health():
     return {
         "status": "ok",
-        "provider": "OpenRouter",
-        "model": OPENROUTER_MODEL,
-        "configured": bool(api_key()),
+        "provider": "OpenAI",
+        "model": OPENAI_MODEL,
+        "configured": bool(os.getenv("OPENAI_API_KEY", "").strip()),
     }
 
