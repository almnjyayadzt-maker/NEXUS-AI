import re
import random

TONE_HOOKS = {
    "حماسي": [
        "استعد لاكتشاف شيء مدهش عن {topic}!",
        "هل تعرف الحقيقة وراء {topic}؟",
        "هناك تفاصيل مثيرة عن {topic} قد لا تعرفها!"
    ],
    "تعليمي": [
        "دعنا نتعرف على {topic} بطريقة بسيطة.",
        "في هذا الفيديو سنشرح {topic} خطوة بخطوة."
    ],
    "كوميدي خفيف": [
        "تخيل أن {topic} أسهل مما كنت تتوقع!",
        "هل تظن أنك تعرف كل شيء عن {topic}؟"
    ],
    "رسمي": [
        "نقدم لكم شرحًا منظمًا حول {topic}.",
        "نتناول اليوم أهم المعلومات المتعلقة بـ {topic}."
    ]
}

def make_hashtags(topic):
    words = re.findall(r"[\w\u0600-\u06FF]+", topic)
    tags = ["#NEXUSAI", "#معلومات", "#تعلم"]
    for word in words[:3]:
        tag = "#" + word
        if tag not in tags:
            tags.append(tag)
    return tags[:6]

def generate(topic, platform="YouTube",
             content_type="فيديو قصير", tone="حماسي"):
    topic = str(topic).strip()[:180]
    if not topic:
        raise ValueError("الموضوع مطلوب")

    hooks = TONE_HOOKS.get(tone, TONE_HOOKS["حماسي"])
    hook = random.choice(hooks).format(topic=topic)

    title = f"{topic} | اكتشف أهم المعلومات"

    script = "\n".join([
        f"[المقدمة]\n{hook}",
        f"[النقطة الأولى]\nابدأ بتعريف {topic} وشرح معناه.",
        f"[النقطة الثانية]\nاعرض أهم المعلومات والتفاصيل المرتبطة بالموضوع.",
        f"[النقطة الثالثة]\nاذكر مثالًا واضحًا يساعد المشاهد على الفهم.",
        "[الخاتمة]\nما المعلومة الجديدة التي تعلمتها؟ شاركنا رأيك في التعليقات.",
        "تابع NEXUS AI للمزيد من المحتوى."
    ])

    caption = (
        f"اكتشف معنا {topic} بأسلوب بسيط ومنظم. "
        "شاركنا رأيك وأسئلتك في التعليقات."
    )

    return {
        "platform": platform,
        "content_type": content_type,
        "title": title,
        "caption": caption,
        "script": script,
        "hashtags": make_hashtags(topic),
        "status": "draft",
        "scheduled_for": "",
        "engine": "NEXUS Free Local Engine",
        "notice": "توليد محلي مجاني بالقواعد والقوالب، وليس نموذجًا لغويًا."
    }
