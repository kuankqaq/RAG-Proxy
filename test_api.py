import asyncio
import httpx
import json
import sys
sys.stdout.reconfigure(encoding='utf-8')

async def test():
    async with httpx.AsyncClient(timeout=120, proxy=None) as client:
        # 测试1: 基本聊天
        print("=== 测试1: 基本聊天 ===")
        r = await client.post(
            "http://localhost:9191/v1/chat/completions",
            headers={"Authorization": "Bearer sk-rag-proxy-default-key"},
            json={
                "model": "Qwen/Qwen3-8B",
                "messages": [{"role": "user", "content": "我叫小明，我是Python开发者，喜欢用FastAPI。请记住这些。"}],
                "stream": False,
            },
        )
        print(f"Status: {r.status_code}")
        if r.status_code == 200:
            data = r.json()
            content = data["choices"][0]["message"].get("content", "")
            print(f"Response: {content[:200]}")
        else:
            print(f"Error: {r.text}")

        # 等待记忆提取完成
        print("\n等待记忆提取...")
        await asyncio.sleep(10)

        # 测试2: 检查统计
        print("\n=== 测试2: 统计 ===")
        r = await client.get(
            "http://localhost:9191/api/admin/stats",
            headers={"Authorization": "Bearer sk-rag-proxy-default-key"},
        )
        print(json.dumps(r.json(), ensure_ascii=False, indent=2))

        # 测试3: 检查记忆
        print("\n=== 测试3: 记忆列表 ===")
        r = await client.get(
            "http://localhost:9191/api/admin/memories",
            headers={"Authorization": "Bearer sk-rag-proxy-default-key"},
        )
        memories = r.json()
        print(json.dumps(memories, ensure_ascii=False, indent=2)[:500])

        # 测试4: 手动添加记忆
        print("\n=== 测试4: 手动添加记忆 ===")
        r = await client.post(
            "http://localhost:9191/api/admin/memories",
            headers={"Authorization": "Bearer sk-rag-proxy-default-key"},
            json={"content": "小明喜欢吃火锅", "category": "preference"},
        )
        print(json.dumps(r.json(), ensure_ascii=False))

        # 测试5: RAG 检索测试
        print("\n=== 测试5: RAG 检索 ===")
        r = await client.post(
            "http://localhost:9191/v1/chat/completions",
            headers={"Authorization": "Bearer sk-rag-proxy-default-key"},
            json={
                "model": "Qwen/Qwen3-8B",
                "messages": [{"role": "user", "content": "你还记得我叫什么名字吗？我喜欢吃什么？"}],
                "stream": False,
            },
        )
        if r.status_code == 200:
            data = r.json()
            content = data["choices"][0]["message"].get("content", "")
            print(f"Response: {content[:300]}")
        else:
            print(f"Error: {r.text}")

asyncio.run(test())
