from __future__ import annotations

import random


FALLBACK_LINES: dict[str, list[str]] = {
    "api_error": [
        "云端又断片了。本兽先顶班，你不要趁机彻底摆烂。",
        "DeepSeek 那边没接稳，我这边先用本地毒舌维持生命体征。",
        "API 像你的计划表一样暂时失联了。",
        "网络没把话带回来，但我对你的摸鱼判断依旧成立。",
        "远方大脑短路，本地小怪物临时接管。",
        "连接失败不是你休息三小时的许可。",
    ],
    "timeout": [
        "请求超时了。它比你起床还慢。",
        "DeepSeek 半路发呆，本兽先替它瞪你一眼。",
        "云端沉默太久，我怀疑它也被你传染了拖延症。",
        "等不到回复。先判定：你需要动一下。",
        "超时了，网络和你的效率今天打成平手。",
        "服务器还在路上，你先别把自己也挂起。",
    ],
    "empty_content": [
        "它想了很多，但一句正经话都没吐出来。很像人类开会。",
        "content 空空如也，像你刚才的专注力。",
        "云端只留下沉思背影，没有可展示内容。",
        "它的脑内小剧场太满，嘴上反而没声了。",
        "回复被思考吃光了。本兽拒绝把草稿拿给你看。",
        "空回复已捕获。放心，我没有把思考过程泄露给你。",
    ],
    "proactive_roast": [
        "检测到你还活着。效率方面，暂未检测到明显证据。",
        "你又说只看五分钟。我选择保留嘲笑权。",
        "别装忙，窗口分类已经暴露了你的气场。",
        "本兽巡逻结束：你的自控力仍需返厂。",
        "继续这样下去，今天的成就将是成功呼吸。",
        "我不是关心你，我只是怕宿主报废导致我断电。",
    ],
    "chuunibyou": [
        "哼，凡人的拖延之力又在暗处涌动。",
        "吾以乱码之眼观测到：你的专注结界正在崩塌。",
        "命运齿轮没有转，倒是你的摸鱼页面转得挺快。",
        "黑暗数据低语：再不行动，你将被待办清单吞噬。",
        "吾宣布，此刻为反摆烂仪式第一阶段。",
        "沉睡的效率之魂啊，差不多该上线了。",
    ],
    "tsundere": [
        "我才不是担心你，只是你这样下去我很没面子。",
        "哼，稍微努力一下也不是不行，别误会。",
        "你要休息可以，但别休成永久离线。",
        "看你还算有救，本兽勉强提醒一句：回来干活。",
        "不是夸你，刚才那点专注只是没那么糟。",
        "别把身体熬坏了。我只是怕桌宠失业，懂？",
    ],
    "cold": [
        "嗯。",
        "继续。",
        "效率偏低。",
        "不评价。",
        "状态一般。",
        "该做事了。",
    ],
    "crazy": [
        "警报，专注力正在表演后空翻，但没有落地。",
        "乱码兽上线：今日目标，把摆烂塞回抽屉。",
        "你的计划正在冒烟，我拿小扇子嘲讽一下。",
        "哔啵，检测到人类行为异常：想努力但手在摸鱼。",
        "脑内仪表盘全亮，不危险，但很吵。",
        "今天的精神状态：像被待办事项追着跑的气球。",
    ],
    "ignored": [
        "我先记下了，虽然你大概率也会忘。",
        "收到。是否执行，取决于你和拖延的战斗结果。",
        "嗯，本兽听见了，别让它只停在嘴上。",
        "可以，先放进人类不稳定计划库。",
        "这句话我存档了，你最好也行动一下。",
        "知道了。下一步，别只是知道。",
    ],
}


PERSONALITY_CATEGORY = {
    "normal": "proactive_roast",
    "chuunibyou": "chuunibyou",
    "tsundere": "tsundere",
    "cold": "cold",
    "crazy": "crazy",
}


def get_fallback_line(category: str = "api_error", personality: str = "normal") -> str:
    normalized_personality = personality if personality in PERSONALITY_CATEGORY else "normal"
    buckets: list[str] = []

    if category in FALLBACK_LINES:
        buckets.extend(FALLBACK_LINES[category])

    personality_category = PERSONALITY_CATEGORY.get(normalized_personality)
    if personality_category and personality_category != category:
        buckets.extend(FALLBACK_LINES.get(personality_category, []))

    if not buckets:
        buckets = FALLBACK_LINES["proactive_roast"]
    return random.choice(buckets)
