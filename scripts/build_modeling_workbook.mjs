import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const projectRoot = "C:/pycharm/group_4";
const dataDir = path.join(projectRoot, "outputs/modeling_tables");
const previewDir = path.join(dataDir, "artifact_build/previews");
const outputPath = path.join(dataDir, "微博用户特征与关系表.xlsx");

await fs.mkdir(previewDir, { recursive: true });

async function readJson(name) {
  return JSON.parse(await fs.readFile(path.join(dataDir, name), "utf8"));
}

const summaryData = await readJson("modeling_summary.json");
const featurePayload = await readJson("user_features.json");
const definitionPayload = await readJson("feature_definitions.json");
const coreEdgePayload = await readJson("core_user_edges.json");
const outwardEdgePayload = await readJson("user_edges.json");
const validationPayload = await readJson("screening_validation_sample.json");

const outwardSamplePayload = {
  columns: outwardEdgePayload.columns,
  data: outwardEdgePayload.data.slice(0, 3000),
};

function columnLetter(index) {
  let number = index + 1;
  let result = "";
  while (number > 0) {
    const remainder = (number - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    number = Math.floor((number - 1) / 26);
  }
  return result;
}

function headerIndex(payload, header) {
  const index = payload.columns.indexOf(header);
  if (index < 0) throw new Error(`Missing column: ${header}`);
  return index;
}

function countFeatureValue(header, expected) {
  const index = headerIndex(featurePayload, header);
  return featurePayload.data.filter((row) => row[index] === expected).length;
}

const highConfidenceUsers = countFeatureValue("高可信重复参与标记", 1);
const recommendedFeatureCount = definitionPayload.data.filter((row) => row[2] === "是").length;

const workbook = Workbook.create();
const overview = workbook.worksheets.add("研究说明");

function addPayloadSheet(name, payload) {
  const sheet = workbook.worksheets.add(name);
  const values = [payload.columns, ...payload.data.map((row) => row.map((value) => value ?? ""))];
  sheet.getRangeByIndexes(0, 0, values.length, values[0].length).values = values;
  return sheet;
}

const definitions = addPayloadSheet("特征定义", definitionPayload);
const features = addPayloadSheet("用户特征", featurePayload);
const coreEdges = addPayloadSheet("核心关系", coreEdgePayload);
const outwardSample = addPayloadSheet("对外关系样例", outwardSamplePayload);
const validation = addPayloadSheet("筛选验证", validationPayload);

function styleDataSheet(sheet, tableName) {
  const used = sheet.getUsedRange(true);
  const rowCount = used.rowCount;
  const columnCount = used.columnCount;
  const lastColumn = columnLetter(columnCount - 1);
  const headers = sheet.getRangeByIndexes(0, 0, 1, columnCount).values[0].map((value) => String(value ?? ""));

  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);
  used.format.font = { name: "Microsoft YaHei", size: 9, color: "#263238" };
  used.format.verticalAlignment = "center";
  used.format.rowHeight = 22;
  sheet.getRangeByIndexes(0, 0, 1, columnCount).format = {
    fill: "#24465F",
    font: { name: "Microsoft YaHei", size: 9, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    rowHeight: 38,
  };

  for (let index = 0; index < headers.length; index += 1) {
    const header = headers[index];
    const column = sheet.getRange(`${columnLetter(index)}:${columnLetter(index)}`);
    if (["微博正文"].includes(header)) column.format.columnWidth = 70;
    else if (["计算或含义", "筛选原因", "备注", "错误类型"].includes(header)) column.format.columnWidth = 36;
    else if (["强关联证据", "地域证据", "民族证据", "文化证据", "源关键词"].includes(header)) column.format.columnWidth = 28;
    else if (["微博认证", "源用户昵称", "目标用户昵称", "用户昵称", "数据昵称"].includes(header)) column.format.columnWidth = 22;
    else if (["微博ID", "用户ID", "源用户ID", "目标用户ID", "原始链接"].includes(header)) column.format.columnWidth = 22;
    else if (["发布时间", "首次采集时间", "最近采集时间", "首次相关发文时间", "最近相关发文时间"].includes(header)) column.format.columnWidth = 20;
    else column.format.columnWidth = Math.min(18, Math.max(10, header.length + 3));
  }

  if (rowCount > 1) {
    const table = sheet.tables.add(`A1:${lastColumn}${rowCount}`, true, tableName);
    table.style = "TableStyleMedium2";
    table.showFilterButton = true;
  }

  for (const idHeader of ["微博ID", "用户ID", "源用户ID", "目标用户ID"]) {
    const index = headers.indexOf(idHeader);
    if (index >= 0 && rowCount > 1) {
      const letter = columnLetter(index);
      sheet.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "@";
    }
  }

  for (const dateHeader of ["发布时间", "首次采集时间", "最近采集时间", "首次相关发文时间", "最近相关发文时间"]) {
    const index = headers.indexOf(dateHeader);
    if (index >= 0 && rowCount > 1) {
      const letter = columnLetter(index);
      sheet.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "yyyy-mm-dd hh:mm";
    }
  }
}

styleDataSheet(definitions, "FeatureDefinitionsTable");
styleDataSheet(features, "UserFeaturesTable");
styleDataSheet(coreEdges, "CoreEdgesTable");
styleDataSheet(outwardSample, "OutwardEdgeSampleTable");
styleDataSheet(validation, "ValidationSampleTable");

const featureRows = features.getUsedRange(true).rowCount;
const featureHeaders = featurePayload.columns;
const isolationIndex = featureHeaders.indexOf("核心图孤立标记");
if (isolationIndex >= 0) {
  const letter = columnLetter(isolationIndex);
  features.getRange(`${letter}2:${letter}${featureRows}`).conditionalFormats.add("cellValue", {
    operator: "equalTo",
    formula: 1,
    format: { fill: "#FFF1CC", font: { color: "#7A5410" } },
  });
}

const validationRows = validation.getUsedRange(true).rowCount;
const validationHeaders = validationPayload.columns;
for (const header of ["标注人1结论", "标注人2结论", "最终结论"]) {
  const index = validationHeaders.indexOf(header);
  if (index >= 0) {
    const letter = columnLetter(index);
    validation.getRange(`${letter}2:${letter}${validationRows}`).dataValidation = {
      rule: { type: "list", values: ["保留", "排除", "不确定"] },
    };
  }
}
const errorTypeIndex = validationHeaders.indexOf("错误类型");
if (errorTypeIndex >= 0) {
  const letter = columnLetter(errorTypeIndex);
  validation.getRange(`${letter}2:${letter}${validationRows}`).dataValidation = {
    rule: {
      type: "list",
      values: ["非海南内容", "普通景点/美食", "行政区误匹配", "关键词歧义", "广告/无关", "信息不足", "其他"],
    },
  };
}
const sourceIndex = validationHeaders.indexOf("样本来源");
if (sourceIndex >= 0) {
  const letter = columnLetter(sourceIndex);
  const sourceRange = validation.getRange(`${letter}2:${letter}${validationRows}`);
  sourceRange.conditionalFormats.add("containsText", {
    text: "自动保留",
    format: { fill: "#DCEFE2", font: { color: "#245B35", bold: true } },
  });
  sourceRange.conditionalFormats.add("containsText", {
    text: "待复核",
    format: { fill: "#FFF1CC", font: { color: "#7A5410", bold: true } },
  });
}

overview.showGridLines = false;
overview.getRange("A1:H1").merge();
overview.getRange("A1").values = [["海南民族文化旅游微博用户建模数据"]];
overview.getRange("A1:H1").format = {
  fill: "#24465F",
  font: { name: "Microsoft YaHei", size: 16, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
  rowHeight: 40,
};
overview.getRange("A2:H2").merge();
overview.getRange("A2").values = [["研究对象：参与海南民族文化旅游议题传播的微博用户，不推断用户真实民族身份。"]];
overview.getRange("A2:H2").format = {
  fill: "#E8F1F5",
  font: { name: "Microsoft YaHei", size: 10, color: "#24465F" },
  wrapText: true,
  rowHeight: 28,
};

overview.getRange("A4:B4").values = [["数据指标", "数值"]];
overview.getRange("A5:A14").values = [
  ["核心用户数"],
  ["用户特征字段数"],
  ["建议建模字段数"],
  ["高可信重复参与用户数"],
  ["核心用户对外原始关系数"],
  ["核心用户对外去重边数"],
  ["核心用户内部去重边数"],
  ["核心图非孤立用户数"],
  ["核心图孤立用户数"],
  ["筛选验证样本数"],
];
overview.getRange("B5:B14").values = [
  [summaryData["核心用户数"]],
  [featurePayload.columns.length],
  [recommendedFeatureCount],
  [highConfidenceUsers],
  [summaryData["核心用户对外关系原始记录数"]],
  [summaryData["核心用户对外有向边数"]],
  [summaryData["核心用户内部有向边数"]],
  [summaryData["核心图非孤立用户数"]],
  [summaryData["核心图孤立用户数"]],
  [summaryData["验证样本数"]],
];

overview.getRange("D4:H4").values = [["文件/工作表", "对象", "主要用途", "是否直接聚类", "说明"]];
overview.getRange("D5:H9").values = [
  ["用户特征", "1,221名核心用户", "用户聚类主表", "是", "按特征定义表筛选建模字段并标准化"],
  ["user_edges.csv", "核心用户→全部互动对象", "生成互动行为特征", "间接使用", "完整77,214条去重边，Excel仅展示前3,000条"],
  ["核心关系", "核心用户→核心用户", "网络可视化、社区结果补充", "谨慎", "仅276条边，网络指标不宜单独承担主要结论"],
  ["筛选验证", "200条自动保留+200条待复核", "估计筛选准确性", "否", "建议两人独立标注后形成最终结论"],
  ["特征定义", "全部110个字段", "解释字段和选择变量", "否", "标为“是”的字段是首轮候选，并非必须全部保留"],
];

overview.getRange("A16:H16").merge();
overview.getRange("A16").values = [["建议执行顺序"]];
const executionSteps = [
  ["1", "人工验证", "完成400条样本双人标注", "先判断筛选规则是否可靠"],
  ["2", "特征整理", "剔除ID、昵称、日期文本和高度重复的原始字段", "保留用户属性、内容兴趣、互动行为三类主视图"],
  ["3", "基线聚类", "StandardScaler + KMeans", "在K=3~8之间比较轮廓系数、CH和DBI"],
  ["4", "改进实验", "多视图加权或对比学习表示", "与单视图、直接拼接和KMeans基线比较"],
  ["5", "解释结果", "给各群体命名并展示代表用户、主题偏好和互动特征", "核心网络仅作补充证据"],
];
for (let index = 0; index < executionSteps.length; index += 1) {
  const row = 17 + index;
  const [step, phase, action, purpose] = executionSteps[index];
  overview.getRange(`C${row}:E${row}`).merge();
  overview.getRange(`F${row}:H${row}`).merge();
  overview.getRange(`A${row}`).values = [[step]];
  overview.getRange(`B${row}`).values = [[phase]];
  overview.getRange(`C${row}`).values = [[action]];
  overview.getRange(`F${row}`).values = [[purpose]];
}

overview.getRange("A23:H23").merge();
overview.getRange("A23").values = [["重要判断"]];
overview.getRange("A24:H27").merge();
overview.getRange("A24").values = [[
  "这批数据足够完成以用户多视图聚类为主线的课程报告或普通会议小论文。核心用户之间的关系较稀疏，所以研究主结论应来自用户属性、内容兴趣和全部对外互动行为；核心图的PageRank、连通分量和社区结构用于补充解释，并在消融实验中单独报告其增益。",
]];

overview.getRange("A4:B14").format = {
  font: { name: "Microsoft YaHei", size: 10, color: "#263238" },
  borders: { preset: "inside", style: "thin", color: "#C7D5DD" },
};
overview.getRange("D4:H9").format = {
  font: { name: "Microsoft YaHei", size: 10, color: "#263238" },
  borders: { preset: "inside", style: "thin", color: "#C7D5DD" },
  wrapText: true,
  verticalAlignment: "top",
};
overview.getRange("A4:B4").format = { fill: "#2F7D75", font: { bold: true, color: "#FFFFFF" } };
overview.getRange("D4:H4").format = { fill: "#2F7D75", font: { bold: true, color: "#FFFFFF" } };
overview.getRange("B5:B14").format.numberFormat = "#,##0";
overview.getRange("A16:H16").format = { fill: "#DDE9ED", font: { bold: true, color: "#24465F" } };
overview.getRange("A17:H21").format = {
  font: { name: "Microsoft YaHei", size: 10, color: "#263238" },
  borders: { preset: "inside", style: "thin", color: "#D5DEE3" },
  wrapText: true,
  verticalAlignment: "center",
  rowHeight: 32,
};
overview.getRange("A17:A21").format = { fill: "#EAF2F1", font: { bold: true, color: "#2F7D75" }, horizontalAlignment: "center" };
overview.getRange("A23:H23").format = { fill: "#F0C96A", font: { bold: true, color: "#553E08" } };
overview.getRange("A24:H27").format = {
  fill: "#FFF7E3",
  font: { name: "Microsoft YaHei", size: 10, color: "#553E08" },
  wrapText: true,
  verticalAlignment: "top",
};
overview.getRange("A:H").format.font = { name: "Microsoft YaHei", size: 10, color: "#263238" };
overview.getRange("A1:H1").format.font = { name: "Microsoft YaHei", size: 16, bold: true, color: "#FFFFFF" };
overview.getRange("A:A").format.columnWidth = 10;
overview.getRange("B:B").format.columnWidth = 21;
overview.getRange("C:C").format.columnWidth = 22;
overview.getRange("D:D").format.columnWidth = 19;
overview.getRange("E:E").format.columnWidth = 22;
overview.getRange("F:F").format.columnWidth = 20;
overview.getRange("G:G").format.columnWidth = 16;
overview.getRange("H:H").format.columnWidth = 38;
overview.freezePanes.freezeRows(2);

const summaryCheck = await workbook.inspect({
  kind: "table",
  sheetId: "研究说明",
  range: "A1:H27",
  include: "values,formulas",
  tableMaxRows: 30,
  tableMaxCols: 8,
  maxChars: 12000,
});
console.log(summaryCheck.ndjson);

for (const sheetName of ["研究说明", "特征定义", "用户特征", "核心关系", "对外关系样例", "筛选验证"]) {
  const errorCheck = await workbook.inspect({
    kind: "match",
    sheetId: sheetName,
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
    options: { useRegex: true, maxResults: 100 },
    summary: `${sheetName} formula error scan`,
    maxChars: 3000,
  });
  console.log(errorCheck.ndjson);
}

const previewRanges = [
  ["研究说明", "A1:H27"],
  ["特征定义", "A1:D24"],
  ["用户特征", "A1:Z16"],
  ["核心关系", "A1:S18"],
  ["对外关系样例", "A1:S18"],
  ["筛选验证", "A1:W18"],
];
for (const [sheetName, range] of previewRanges) {
  const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
  await fs.writeFile(path.join(previewDir, `${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(JSON.stringify({ outputPath, sheets: previewRanges.map(([name]) => name) }, null, 2));
