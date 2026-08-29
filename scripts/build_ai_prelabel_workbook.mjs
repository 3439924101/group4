import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const projectRoot = "C:/pycharm/group_4";
const dataDir = path.join(projectRoot, "outputs/modeling_tables/ai_prelabels");
const previewDir = path.join(dataDir, "artifact_build/previews");
const outputPath = path.join(dataDir, "AI预标注_只需人工复核54条.xlsx");

await fs.mkdir(previewDir, { recursive: true });

async function readJson(name) {
  return JSON.parse(await fs.readFile(path.join(dataDir, name), "utf8"));
}

const allPayload = await readJson("ai_prelabel_all.json");
const reviewPayload = await readJson("human_review_subset.json");

const preferredColumns = [
  "样本编号", "复核安排", "样本来源", "微博正文", "AI建议结论", "AI置信度", "AI判断理由", "AI错误类型",
  "最终结论", "错误类型", "备注", "微博ID", "用户ID", "用户昵称", "发布时间", "源关键词", "主题类别",
  "筛选状态", "筛选原因", "强关联证据", "地域证据", "民族证据", "文化证据", "原始链接",
  "标注人1", "标注人1结论", "标注人2", "标注人2结论",
];

function reorder(payload) {
  const indexes = preferredColumns.map((column) => payload.columns.indexOf(column));
  if (indexes.some((index) => index < 0)) throw new Error("AI prelabel payload is missing a required column");
  return {
    columns: preferredColumns,
    data: payload.data.map((row) => indexes.map((index) => row[index] ?? "")),
  };
}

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

const workbook = Workbook.create();

function addSheet(name, payload) {
  const reordered = reorder(payload);
  const sheet = workbook.worksheets.add(name);
  const values = [reordered.columns, ...reordered.data];
  sheet.getRangeByIndexes(0, 0, values.length, values[0].length).values = values;
  return { sheet, payload: reordered };
}

const review = addSheet("只需复核这54条", reviewPayload);
const all = addSheet("全部400条AI结果", allPayload);

function styleSheet(sheet, payload, tableName, rowHeight) {
  const rowCount = payload.data.length + 1;
  const columnCount = payload.columns.length;
  const lastColumn = columnLetter(columnCount - 1);

  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);
  sheet.getRangeByIndexes(0, 0, rowCount, columnCount).format = {
    font: { name: "Microsoft YaHei", size: 9, color: "#263238" },
    verticalAlignment: "top",
    rowHeight,
  };
  sheet.getRangeByIndexes(0, 0, 1, columnCount).format = {
    fill: "#24465F",
    font: { name: "Microsoft YaHei", size: 9, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    rowHeight: 38,
  };

  for (let index = 0; index < payload.columns.length; index += 1) {
    const header = payload.columns[index];
    const column = sheet.getRange(`${columnLetter(index)}:${columnLetter(index)}`);
    if (header === "微博正文") column.format.columnWidth = 78;
    else if (header === "AI判断理由") column.format.columnWidth = 42;
    else if (["源关键词", "强关联证据", "地域证据", "民族证据", "文化证据"].includes(header)) column.format.columnWidth = 28;
    else if (["备注", "筛选原因"].includes(header)) column.format.columnWidth = 30;
    else if (["微博ID", "用户ID", "原始链接"].includes(header)) column.format.columnWidth = 22;
    else if (["发布时间"].includes(header)) column.format.columnWidth = 20;
    else if (["用户昵称"].includes(header)) column.format.columnWidth = 20;
    else column.format.columnWidth = Math.min(18, Math.max(11, header.length + 3));
  }

  const table = sheet.tables.add(`A1:${lastColumn}${rowCount}`, true, tableName);
  table.style = "TableStyleMedium2";
  table.showFilterButton = true;

  for (const idHeader of ["微博ID", "用户ID"]) {
    const index = payload.columns.indexOf(idHeader);
    const letter = columnLetter(index);
    sheet.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "@";
  }

  for (const conclusionHeader of ["最终结论", "标注人1结论", "标注人2结论"]) {
    const index = payload.columns.indexOf(conclusionHeader);
    const letter = columnLetter(index);
    sheet.getRange(`${letter}2:${letter}${rowCount}`).dataValidation = {
      rule: { type: "list", values: ["保留", "排除", "不确定"] },
    };
  }
  const errorIndex = payload.columns.indexOf("错误类型");
  const errorLetter = columnLetter(errorIndex);
  sheet.getRange(`${errorLetter}2:${errorLetter}${rowCount}`).dataValidation = {
    rule: {
      type: "list",
      values: ["非海南内容", "普通景点/美食", "行政区误匹配", "关键词歧义", "广告/无关", "信息不足", "其他"],
    },
  };

  const aiIndex = payload.columns.indexOf("AI建议结论");
  const aiLetter = columnLetter(aiIndex);
  const aiRange = sheet.getRange(`${aiLetter}2:${aiLetter}${rowCount}`);
  aiRange.conditionalFormats.add("containsText", {
    text: "保留",
    format: { fill: "#DCEFE2", font: { color: "#245B35", bold: true } },
  });
  aiRange.conditionalFormats.add("containsText", {
    text: "排除",
    format: { fill: "#F7D9D6", font: { color: "#8A2B24", bold: true } },
  });
  aiRange.conditionalFormats.add("containsText", {
    text: "不确定",
    format: { fill: "#FFF1CC", font: { color: "#7A5410", bold: true } },
  });

  const reviewIndex = payload.columns.indexOf("复核安排");
  const reviewLetter = columnLetter(reviewIndex);
  const reviewRange = sheet.getRange(`${reviewLetter}2:${reviewLetter}${rowCount}`);
  reviewRange.conditionalFormats.add("containsText", {
    text: "必须复核",
    format: { fill: "#FFF1CC", font: { color: "#7A5410", bold: true } },
  });
  reviewRange.conditionalFormats.add("containsText", {
    text: "抽样复核",
    format: { fill: "#E8F1F5", font: { color: "#24465F", bold: true } },
  });
}

styleSheet(review.sheet, review.payload, "HumanReviewTable", 54);
styleSheet(all.sheet, all.payload, "AllAiPrelabelsTable", 34);

const inspectResult = await workbook.inspect({
  kind: "table",
  sheetId: "只需复核这54条",
  range: "A1:N18",
  include: "values,formulas",
  tableMaxRows: 18,
  tableMaxCols: 14,
  maxChars: 14000,
});
console.log(inspectResult.ndjson);

const errorCheck = await workbook.inspect({
  kind: "match",
  sheetId: "只需复核这54条",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "formula error scan",
  maxChars: 3000,
});
console.log(errorCheck.ndjson);

for (const [sheetName, range] of [["只需复核这54条", "A1:N18"], ["全部400条AI结果", "A1:N18"]]) {
  const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
  await fs.writeFile(path.join(previewDir, `${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(JSON.stringify({ outputPath, sheets: ["只需复核这54条", "全部400条AI结果"] }, null, 2));
