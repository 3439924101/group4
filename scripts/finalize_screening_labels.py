import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(r"C:\pycharm\group_4")
INPUT_PATH = PROJECT_ROOT / "outputs/modeling_tables/ai_prelabels/ai_prelabel_all.csv"
OUTPUT_DIR = PROJECT_ROOT / "outputs/modeling_tables/final_screening"

FINAL_KEEP_FROM_UNCERTAIN = {"V261", "V270", "V324", "V388"}

FINAL_REASONS = {
    "V194": "普通三亚游记中仅提到试穿未指明民族的服饰，缺少黎苗文化证据",
    "V214": "主体是儋州调声和东坡旅游，黎歌只出现在历史引用中，不作为黎苗文化样本",
    "V233": "山栏酒语境与黎族文化关系不明确，“黎社长”更像人物称谓",
    "V244": "可见正文是琼海城市宣传，未出现苗绣、五色饭或其他民族文化内容",
    "V245": "可见正文是普通海南餐饮推荐，未呈现黎族竹筒饭的文化信息",
    "V254": "可见正文是消博会海南产品展示，未出现可确认的黎锦内容",
    "V261": "正文明确介绍三亚黎村槟榔村，属于海南黎族村落旅游传播内容",
    "V270": "正文是三亚非遗名录信息，且采集关键词为钱铃棍，作为海南民族非遗相关内容保留",
    "V324": "正文讨论苗族婚礼习俗并与海南临高婚俗对照，属于海南语境下的民族文化传播",
    "V327": "主体是小酒馆端午营销，山兰酒没有与黎族文化建立明确关系",
    "V348": "只有槟榔谷旅游日记字样，没有具体民族文化事项或体验信息",
    "V349": "正文主要介绍五指山雨林康养旅游，可见内容没有黎苗文化事项",
    "V352": "正文是全国性非遗与李子柒内容，可见部分没有海南黎陶信息",
    "V388": "正文是三亚文博会活动，采集关键词为织黎锦，作为海南文化展会中的黎锦传播内容保留",
}


def main() -> None:
    data = pd.read_csv(INPUT_PATH, dtype=str, encoding="utf-8-sig").fillna("")
    data["最终结论"] = data["AI建议结论"]
    data.loc[data["AI建议结论"].eq("不确定"), "最终结论"] = "排除"
    data.loc[data["样本编号"].isin(FINAL_KEEP_FROM_UNCERTAIN), "最终结论"] = "保留"

    data["最终判断依据"] = data["AI判断理由"]
    for sample_id, reason in FINAL_REASONS.items():
        data.loc[data["样本编号"].eq(sample_id), "最终判断依据"] = reason

    data["错误类型"] = ""
    excluded = data["最终结论"].eq("排除")
    data.loc[excluded, "错误类型"] = data.loc[excluded, "AI错误类型"].replace("", "信息不足")
    data.loc[data["样本编号"].isin({"V194", "V214", "V233", "V244", "V245", "V254", "V327", "V348", "V349", "V352"}), "错误类型"] = "信息不足"
    data["纳入后续分析"] = data["最终结论"].eq("保留").astype(int)
    data["标注方式"] = "Codex语义筛选（无人工双标）"
    data["复核安排"] = "已完成最终判断"

    auto = data[data["样本来源"].eq("自动保留")]
    pending = data[data["样本来源"].eq("待复核")]
    summary = {
        "总样本数": int(len(data)),
        "最终保留": int(data["最终结论"].eq("保留").sum()),
        "最终排除": int(data["最终结论"].eq("排除").sum()),
        "自动保留样本数": int(len(auto)),
        "自动保留中最终保留": int(auto["最终结论"].eq("保留").sum()),
        "自动保留中最终排除": int(auto["最终结论"].eq("排除").sum()),
        "自动规则样本通过率": float(auto["最终结论"].eq("保留").mean()),
        "待复核样本数": int(len(pending)),
        "待复核中最终保留": int(pending["最终结论"].eq("保留").sum()),
        "待复核中最终排除": int(pending["最终结论"].eq("排除").sum()),
        "待复核样本相关率": float(pending["最终结论"].eq("保留").mean()),
        "标注性质": "Codex语义筛选，不等同于人工双人标注",
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUTPUT_DIR / "final_screening_labels.csv", index=False, encoding="utf-8-sig")
    data.to_json(OUTPUT_DIR / "final_screening_labels.json", orient="split", index=False, force_ascii=False)
    (OUTPUT_DIR / "final_screening_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
