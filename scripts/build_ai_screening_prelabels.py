import json
import re
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(r"C:\pycharm\group_4")
INPUT_PATH = PROJECT_ROOT / "outputs/modeling_tables/screening_validation_sample.csv"
OUTPUT_DIR = PROJECT_ROOT / "outputs/modeling_tables/ai_prelabels"

AUTO_EXCLUDE = {"V099", "V111"}
AUTO_UNCERTAIN = {"V194"}
AUTO_MEDIUM = {
    "V019", "V028", "V052", "V063", "V095", "V098", "V125", "V131", "V137", "V150", "V180", "V200",
}

PENDING_KEEP = {
    "V206", "V227", "V228", "V267", "V272", "V274", "V281", "V285", "V307", "V313", "V318", "V320",
    "V323", "V334", "V340", "V344", "V345", "V347", "V364", "V380", "V389",
}

PENDING_UNCERTAIN = {
    "V214", "V233", "V244", "V245", "V254", "V261", "V270", "V324", "V327", "V348", "V349", "V352", "V388",
}

REASON_OVERRIDES = {
    "V099": "“三月三”只是广场名称，主体是普通农产品扶贫展销，不是民族文化内容",
    "V111": "“黎锦”是通讯员姓名，不是黎锦织造技艺",
    "V194": "只记录在三亚试穿“少数民族服饰”，没有说明具体民族或文化背景",
    "V214": "主体是儋州调声和东坡旅游，只在引用中提到黎歌，是否属于研究边界不清",
    "V233": "出现山栏酒，但“黎社长”可能是人物称谓，没有明确说明黎族文化",
    "V244": "来源关键词含苗绣和五色饭，但可见正文只是琼海城市宣传",
    "V245": "来源关键词含黎族竹筒饭，但可见正文主要是普通海南餐饮推荐",
    "V254": "来源关键词含黎锦，但截断正文中尚未看到具体黎锦内容",
    "V261": "正文是三亚黎村介绍，但可见部分未呈现明确文化活动",
    "V270": "正文是三亚非遗名录汇总，截断部分无法确认是否包含黎苗项目",
    "V324": "涉及苗族婚礼并提到临高，但无法确认婚礼发生地及是否属于海南苗族",
    "V327": "出现山兰酒和海岛节日，但没有明确说明黎族文化",
    "V348": "只说槟榔谷旅游日记，缺少具体民族文化内容",
    "V349": "来源关键词含黎锦和长桌宴，但正文可见部分主要是雨林康养旅游",
    "V352": "来源关键词含黎陶，但正文可见部分是全国性非遗内容",
    "V388": "来源关键词含织黎锦，但正文可见部分是综合文博会信息",
}

ERROR_OVERRIDES = {
    "V099": "行政区误匹配",
    "V111": "关键词歧义",
}

OTHER_REGION_PATTERN = re.compile(
    r"广西|贵州|云南|西藏|新疆|内蒙古|四川|重庆|浙江|山东|福建|河南|河北|湖南|湖北|江苏|江西|安徽|"
    r"陕西|甘肃|青海|辽宁|吉林|黑龙江|宁夏|北京|上海|天津|广东|北海|黔东南|凯里|榆林|阿坝|腾冲"
)
AMBIGUITY_PATTERN = re.compile(
    r"通讯员.{0,3}黎锦|黎语冰|权龙|龙被|找对歌|歌单|三月三武汉|公众号三月三|鱼茶泡饭|人形Siri|人形龙|"
    r"抢的龙|奶龙|生育搭子|伽马暴|电视剧|演唱会|皮肤|签售会"
)
AD_PATTERN = re.compile(r"报名|电话|地址|旅行社|售卖|下单|抽奖|应募|签售会|楼盘|直播带货")


def text_has_clear_hainan_ethnic_culture(row: pd.Series) -> bool:
    text = row["微博正文"]
    hainan = bool(re.search(r"海南|海口|三亚|五指山|保亭|白沙|昌江|陵水|乐东|琼中|东方|儋州|槟榔谷", text))
    ethnic = bool(re.search(r"黎族|苗族|黎苗|黎家|苗家", text))
    culture = bool(
        re.search(
            r"黎锦|苗绣|三月三|船型屋|藤编|竹编|黎陶|山兰|鱼茶|竹筒饭|盘皇舞|打柴舞|竹竿舞|"
            r"民歌|歌舞|婚俗|服饰|非遗|传统|技艺|文化|村落|博物馆|长桌宴|织机",
            text,
        )
    )
    return (hainan and ethnic and culture) or bool(
        re.search(r"黎族.{0,30}(?:黎锦|船型屋|藤编|黎陶|山兰|鱼茶|竹筒饭|民歌|语言|文化|传统|非遗|技艺)", text)
    )


def exclusion_type(row: pd.Series) -> str:
    text = row["微博正文"]
    if AMBIGUITY_PATTERN.search(text):
        return "关键词歧义"
    if OTHER_REGION_PATTERN.search(text) and not re.search(r"海南|海口|三亚|五指山|保亭|白沙|昌江|陵水|乐东|琼中|东方|儋州", text):
        return "非海南内容"
    if AD_PATTERN.search(text):
        return "广告/无关"
    if row["地域证据"] and not text_has_clear_hainan_ethnic_culture(row):
        if re.search(r"自治县", text):
            return "行政区误匹配"
        return "普通景点/美食"
    return "关键词歧义" if row["源关键词"] else "信息不足"


def judge(row: pd.Series) -> tuple[str, str, str, str]:
    sample_id = row["样本编号"]
    source = row["样本来源"]
    if sample_id in AUTO_EXCLUDE:
        return "排除", "高", REASON_OVERRIDES[sample_id], ERROR_OVERRIDES[sample_id]
    if sample_id in AUTO_UNCERTAIN or sample_id in PENDING_UNCERTAIN:
        return "不确定", "低", REASON_OVERRIDES[sample_id], "信息不足"
    if source == "自动保留":
        confidence = "中" if sample_id in AUTO_MEDIUM or row["筛选状态"] == "自动保留-组合条件" else "高"
        reason = "正文明确涉及海南黎族、苗族文化事项或相关民族文化旅游活动"
        if confidence == "中":
            reason = "正文与海南民族节庆、文化旅游或相关文化事项有关，但主题边界相对宽"
        return "保留", confidence, reason, ""
    if sample_id in PENDING_KEEP:
        confidence = "中" if sample_id in {"V206", "V274", "V323", "V345"} else "高"
        return "保留", confidence, "正文能够确认海南黎族、苗族文化项目、传统饮食、技艺或旅游体验", ""
    return "排除", "高", "正文没有同时形成海南地域与黎苗民族文化的有效语义关联", exclusion_type(row)


def main() -> None:
    data = pd.read_csv(INPUT_PATH, dtype=str, encoding="utf-8-sig").fillna("")
    judged = data.apply(judge, axis=1, result_type="expand")
    judged.columns = ["AI建议结论", "AI置信度", "AI判断理由", "AI错误类型"]
    output = pd.concat([data, judged], axis=1)

    must_review = output["AI建议结论"].eq("不确定") | output["AI置信度"].eq("低")
    output["复核安排"] = "暂不优先"
    output.loc[must_review, "复核安排"] = "必须复核"

    keep_pool = output[output["AI建议结论"].eq("保留") & ~must_review]
    exclude_pool = output[output["AI建议结论"].eq("排除") & ~must_review]
    keep_audit = keep_pool.sample(min(20, len(keep_pool)), random_state=20260829).index
    exclude_audit = exclude_pool.sample(min(20, len(exclude_pool)), random_state=20260830).index
    output.loc[keep_audit.union(exclude_audit), "复核安排"] = "抽样复核"

    review = output[output["复核安排"].ne("暂不优先")].copy()
    order = pd.Categorical(review["复核安排"], ["必须复核", "抽样复核"], ordered=True)
    review = review.assign(_order=order).sort_values(["_order", "样本编号"]).drop(columns="_order")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, frame in {"ai_prelabel_all": output, "human_review_subset": review}.items():
        frame.to_csv(OUTPUT_DIR / f"{name}.csv", index=False, encoding="utf-8-sig")
        frame.to_json(OUTPUT_DIR / f"{name}.json", orient="split", index=False, force_ascii=False)

    summary = {
        "总样本数": int(len(output)),
        "AI建议保留": int(output["AI建议结论"].eq("保留").sum()),
        "AI建议排除": int(output["AI建议结论"].eq("排除").sum()),
        "AI建议不确定": int(output["AI建议结论"].eq("不确定").sum()),
        "必须人工复核": int(output["复核安排"].eq("必须复核").sum()),
        "抽样人工复核": int(output["复核安排"].eq("抽样复核").sum()),
        "人工复核子集总数": int(len(review)),
    }
    (OUTPUT_DIR / "ai_prelabel_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
