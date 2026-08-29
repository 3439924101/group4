import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const projectRoot = "C:/pycharm/group_4";
const processedDir = path.join(projectRoot, "outputs/research_object_tables/processed_data");
const outputDir = path.join(projectRoot, "outputs/research_object_tables");
const previewDir = path.join(outputDir, "artifact_build/previews");
const outputPath = path.join(outputDir, "海南民族文化微博研究对象筛选表.xlsx");

await fs.mkdir(previewDir, { recursive: true });

const rules = JSON.parse(await fs.readFile(path.join(projectRoot, "config/weibo_topic_rules.json"), "utf8"));
const summaryData = JSON.parse(await fs.readFile(path.join(processedDir, "summary.json"), "utf8"));

const workbook = Workbook.create();
const summary = workbook.worksheets.add("筛选说明");
const rulesSheet = workbook.worksheets.add("筛选规则");

async function importJsonTable(fileName, sheetName) {
  const payload = JSON.parse(await fs.readFile(path.join(processedDir, fileName), "utf8"));
  const values = [payload.columns, ...payload.data.map((row) => row.map((value) => value ?? ""))];
  const sheet = workbook.worksheets.add(sheetName);
  if (values.length > 0 && values[0].length > 0) {
    sheet.getRangeByIndexes(0, 0, values.length, values[0].length).values = values;
  }
  return sheet;
}

const related = await importJsonTable("related_weibo_posts.json", "相关微博");
const pending = await importJsonTable("pending_review_posts.json", "待复核微博");
const coreUsers = await importJsonTable("core_users.json", "核心用户");
const reviewSample = await importJsonTable("manual_review_sample.json", "人工复核样本");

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

function sheetHeaders(sheet) {
  const used = sheet.getUsedRange(true);
  const columnCount = used.columnCount;
  return sheet.getRangeByIndexes(0, 0, 1, columnCount).values[0].map((value) => String(value ?? ""));
}

function findColumn(sheet, headerName) {
  const index = sheetHeaders(sheet).indexOf(headerName);
  if (index < 0) throw new Error(`Sheet ${sheet.name} is missing column ${headerName}`);
  return { index, letter: columnLetter(index) };
}

function styleDataSheet(sheet, tableName) {
  const used = sheet.getUsedRange(true);
  const rowCount = used.rowCount;
  const columnCount = used.columnCount;
  const lastColumn = columnLetter(columnCount - 1);

  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);
  used.format.font = { name: "Microsoft YaHei", size: 10, color: "#1F2937" };
  used.format.verticalAlignment = "center";
  sheet.getRangeByIndexes(0, 0, 1, columnCount).format = {
    fill: "#1F4E78",
    font: { name: "Microsoft YaHei", size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    rowHeight: 34,
    borders: { preset: "inside", style: "thin", color: "#D6E4F0" },
  };
  used.format.autofitColumns();
  used.format.rowHeight = 22;
  sheet.getRangeByIndexes(0, 0, 1, columnCount).format.rowHeight = 34;

  const headers = sheetHeaders(sheet);
  for (let index = 0; index < headers.length; index += 1) {
    const header = headers[index];
    const range = sheet.getRange(`${columnLetter(index)}:${columnLetter(index)}`);
    if (["微博正文", "简介"].includes(header)) range.format.columnWidth = 70;
    else if (["源关键词", "关联词标签", "来源关键词", "属性关键词"].includes(header)) range.format.columnWidth = 38;
    else if (["筛选原因", "强关联证据", "地域证据", "民族证据", "文化证据", "人工复核备注"].includes(header)) range.format.columnWidth = 28;
    else if (["微博ID", "用户ID", "原始链接"].includes(header)) range.format.columnWidth = 22;
    else if (["发布时间", "首次相关发文时间", "最近相关发文时间"].includes(header)) range.format.columnWidth = 20;
    else if (["用户昵称", "数据昵称", "属性表昵称", "微博认证", "账号类型", "样本层级"].includes(header)) range.format.columnWidth = 22;
    else range.format.columnWidth = Math.min(18, Math.max(10, header.length + 3));
  }

  if (rowCount > 1) {
    const table = sheet.tables.add(`A1:${lastColumn}${rowCount}`, true, tableName);
    table.style = "TableStyleMedium2";
    table.showFilterButton = true;
  }

  const idHeaders = ["微博ID", "用户ID"];
  for (const idHeader of idHeaders) {
    if (headers.includes(idHeader) && rowCount > 1) {
      const { letter } = findColumn(sheet, idHeader);
      sheet.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "@";
    }
  }
  for (const dateHeader of ["发布时间", "首次相关发文时间", "最近相关发文时间"]) {
    if (headers.includes(dateHeader) && rowCount > 1) {
      const { letter } = findColumn(sheet, dateHeader);
      sheet.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "yyyy-mm-dd hh:mm";
    }
  }
  if (headers.includes("筛选状态") && rowCount > 1) {
    const { letter } = findColumn(sheet, "筛选状态");
    const statusRange = sheet.getRange(`${letter}2:${letter}${rowCount}`);
    statusRange.conditionalFormats.add("containsText", {
      text: "自动保留",
      format: { fill: "#E2F0D9", font: { color: "#215E21", bold: true } },
    });
    statusRange.conditionalFormats.add("containsText", {
      text: "待人工复核",
      format: { fill: "#FFF2CC", font: { color: "#7F6000", bold: true } },
    });
  }
  if (headers.includes("样本层级") && rowCount > 1) {
    const { letter } = findColumn(sheet, "样本层级");
    sheet.getRange(`${letter}2:${letter}${rowCount}`).conditionalFormats.add("containsText", {
      text: "核心样本",
      format: { fill: "#DDEBF7", font: { color: "#1F4E78", bold: true } },
    });
  }
  if (headers.includes("人工复核结论") && rowCount > 1) {
    const { letter } = findColumn(sheet, "人工复核结论");
    sheet.getRange(`${letter}2:${letter}${rowCount}`).dataValidation = {
      rule: { type: "list", values: ["保留", "排除", "不确定"] },
    };
  }
}

styleDataSheet(related, "RelatedPostsTable");
styleDataSheet(pending, "PendingPostsTable");
styleDataSheet(coreUsers, "CoreUsersTable");
styleDataSheet(reviewSample, "ReviewSampleTable");

const relatedRows = related.getUsedRange(true).rowCount;
const pendingRows = pending.getUsedRange(true).rowCount;
const coreRows = coreUsers.getUsedRange(true).rowCount;
const relatedCategory = findColumn(related, "主题类别").letter;

summary.showGridLines = false;
summary.getRange("A1:F1").merge();
summary.getRange("A1").values = [["海南民族文化微博研究对象筛选表"]];
summary.getRange("A1:F1").format = {
  fill: "#1F4E78",
  font: { name: "Microsoft YaHei", size: 16, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
  rowHeight: 38,
};
summary.getRange("A3:B3").values = [["研究对象定义", rules.research_definition]];
summary.getRange("A3").format.font = { bold: true, color: "#1F4E78" };
summary.getRange("B3:F3").merge();
summary.getRange("B3:F3").format = { fill: "#EAF2F8", wrapText: true };

summary.getRange("A5:B5").values = [["关键指标", "数值"]];
summary.getRange("A6:A13").values = [
  ["原始采集行数"], ["去重后微博数"], ["候选微博数"], ["自动保留微博数"],
  ["待人工复核微博数"], ["候选用户数"], ["核心样本用户数"], ["重复参与核心用户数"],
];
summary.getRange("B6:B8").values = [[summaryData["原始采集行数"]], [summaryData["去重后微博数"]], [summaryData["候选微博数"]]];
summary.getRange("B9").formulas = [[`=COUNTA('相关微博'!$A$2:$A$${relatedRows})`]];
summary.getRange("B10").formulas = [[`=COUNTA('待复核微博'!$A$2:$A$${pendingRows})`]];
summary.getRange("B11").values = [[summaryData["候选用户数"]]];
summary.getRange("B12").formulas = [[`=COUNTA('核心用户'!$A$2:$A$${coreRows})`]];
const coreLevel = findColumn(coreUsers, "样本层级").letter;
summary.getRange("B13").formulas = [[`=COUNTIF('核心用户'!$${coreLevel}$2:$${coreLevel}$${coreRows},"核心样本-重复参与")`]];

summary.getRange("D5:E5").values = [["主题类别", "自动保留微博数"]];
const categoryNames = Object.keys(rules.categories);
summary.getRange(`D6:D${5 + categoryNames.length}`).values = categoryNames.map((value) => [value]);
for (let index = 0; index < categoryNames.length; index += 1) {
  const row = 6 + index;
  summary.getRange(`E${row}`).values = [[summaryData["主题类别微博数"][categoryNames[index]]]];
}

summary.getRange("A5:B13").format.borders = { preset: "outside", style: "thin", color: "#A9C4D8" };
summary.getRange("D5:E10").format.borders = { preset: "outside", style: "thin", color: "#A9C4D8" };
summary.getRange("A5:B5").format = { fill: "#5B9BD5", font: { bold: true, color: "#FFFFFF" } };
summary.getRange("D5:E5").format = { fill: "#5B9BD5", font: { bold: true, color: "#FFFFFF" } };
summary.getRange("B6:B13").format.numberFormat = "#,##0";
summary.getRange("E6:E10").format.numberFormat = "#,##0";
summary.getRange("A15:F15").merge();
summary.getRange("A15").values = [["使用说明"]];
summary.getRange("A15:F15").format = { fill: "#D9EAF7", font: { bold: true, color: "#1F4E78" } };
summary.getRange("A16:F20").merge();
summary.getRange("A16").values = [[
  "“相关微博”是规则自动保留的帖子；“待复核微博”只命中宽泛或歧义词，不直接进入模型；“核心用户”至少有1条自动保留微博，同时具备用户属性和互动关系。人工复核时请在结论列选择“保留/排除/不确定”。外围关系用户仅用于计算网络特征，不作为聚类对象。",
]];
summary.getRange("A16:F20").format = { wrapText: true, verticalAlignment: "top", fill: "#F7F9FB" };
summary.getRange("A1:F20").format.font = { name: "Microsoft YaHei", size: 10, color: "#1F2937" };
summary.getRange("A1:F1").format.font = { name: "Microsoft YaHei", size: 16, bold: true, color: "#FFFFFF" };
summary.getRange("A:A").format.columnWidth = 24;
summary.getRange("B:B").format.columnWidth = 18;
summary.getRange("C:C").format.columnWidth = 4;
summary.getRange("D:D").format.columnWidth = 24;
summary.getRange("E:E").format.columnWidth = 18;
summary.getRange("F:F").format.columnWidth = 16;

rulesSheet.showGridLines = false;
rulesSheet.getRange("A1:D1").merge();
rulesSheet.getRange("A1").values = [["可复现筛选规则"]];
rulesSheet.getRange("A1:D1").format = {
  fill: "#1F4E78",
  font: { name: "Microsoft YaHei", size: 15, bold: true, color: "#FFFFFF" },
  rowHeight: 36,
};
rulesSheet.getRange("A3:D3").values = [["规则层级", "判定内容", "处理方式", "说明"]];
const ruleRows = [
  ["候选生成", rules.candidate_terms.join("、"), "进入候选池", "正文、来源关键词或关联标签命中任一候选词"],
  ["地域证据", rules.geography_terms.join("、"), "组合判定", "歧义地名已改为海南东方/东方市等明确写法"],
  ["民族证据", rules.ethnicity_terms.join("、"), "组合判定", "行政区名称中的黎族/苗族字样不单独视为民族文化证据"],
  ["文化证据", rules.culture_terms.join("、"), "组合判定", "景点和美食必须出现文化、传统、民俗或非遗关联"],
  ["自动保留", "强关联短语，或地域+民族+文化三类证据同时成立", "进入相关微博表", "用于生成核心用户"],
  ["待人工复核", "只命中宽泛、歧义或来源关键词", "不直接建模", "从人工复核样本开始检查"],
  ["核心用户", "至少1条自动保留微博 + 用户属性完整 + 存在互动关系", "进入核心用户表", "真实民族身份不作为筛选条件"],
  ["外围节点", "仅在互动关系目标端出现的其他账号", "只计算网络特征", "不参加聚类与身份画像"],
];
rulesSheet.getRange(`A4:D${3 + ruleRows.length}`).values = ruleRows;
rulesSheet.getRange(`A3:D${3 + ruleRows.length}`).format = {
  font: { name: "Microsoft YaHei", size: 10, color: "#1F2937" },
  verticalAlignment: "top",
  wrapText: true,
  borders: { preset: "inside", style: "thin", color: "#D9E2F3" },
};
rulesSheet.getRange("A3:D3").format = { fill: "#5B9BD5", font: { bold: true, color: "#FFFFFF" }, rowHeight: 28 };
rulesSheet.getRange("A:A").format.columnWidth = 18;
rulesSheet.getRange("B:B").format.columnWidth = 65;
rulesSheet.getRange("C:C").format.columnWidth = 20;
rulesSheet.getRange("D:D").format.columnWidth = 48;
rulesSheet.getRange(`A4:D${3 + ruleRows.length}`).format.rowHeight = 56;
rulesSheet.freezePanes.freezeRows(3);

const summaryCheck = await workbook.inspect({
  kind: "table",
  sheetId: "筛选说明",
  range: "A1:F20",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 6,
  maxChars: 8000,
});
console.log(summaryCheck.ndjson);

const errorCheck = await workbook.inspect({
  kind: "match",
  sheetId: "筛选说明",
  range: "A1:F20",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
  maxChars: 3000,
});
console.log(errorCheck.ndjson);

const previewRanges = [
  ["筛选说明", "A1:F20"],
  ["筛选规则", "A1:D11"],
  ["相关微博", "A1:V16"],
  ["待复核微博", "A1:V16"],
  ["核心用户", "A1:Z16"],
  ["人工复核样本", "A1:V16"],
];
for (const [sheetName, range] of previewRanges) {
  const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
  await fs.writeFile(
    path.join(previewDir, `${sheetName}.png`),
    new Uint8Array(await preview.arrayBuffer()),
  );
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(JSON.stringify({ outputPath, sheets: previewRanges.map(([name]) => name) }, null, 2));
