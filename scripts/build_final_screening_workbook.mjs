import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const projectRoot = "C:/pycharm/group_4";
const dataDir = path.join(projectRoot, "outputs/modeling_tables/final_screening");
const previewDir = path.join(dataDir, "artifact_build/previews");
const outputPath = path.join(dataDir, "最终筛选结果_400条.xlsx");

await fs.mkdir(previewDir, { recursive: true });
const payload = JSON.parse(await fs.readFile(path.join(dataDir, "final_screening_labels.json"), "utf8"));
const summaryData = JSON.parse(await fs.readFile(path.join(dataDir, "final_screening_summary.json"), "utf8"));

const preferredColumns = [
  "样本编号", "样本来源", "微博正文", "最终结论", "最终判断依据", "错误类型", "纳入后续分析", "标注方式",
  "微博ID", "用户ID", "用户昵称", "发布时间", "源关键词", "主题类别", "筛选状态", "筛选原因",
  "强关联证据", "地域证据", "民族证据", "文化证据", "原始链接",
];
const indexes = preferredColumns.map((column) => payload.columns.indexOf(column));
if (indexes.some((index) => index < 0)) throw new Error("Final screening payload is missing a required column");
const values = [preferredColumns, ...payload.data.map((row) => indexes.map((index) => row[index] ?? ""))];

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
const result = workbook.worksheets.add("最终筛选结果");
const summary = workbook.worksheets.add("统计说明");
result.getRangeByIndexes(0, 0, values.length, values[0].length).values = values;

const rowCount = values.length;
const columnCount = preferredColumns.length;
const lastColumn = columnLetter(columnCount - 1);
result.showGridLines = false;
result.freezePanes.freezeRows(1);
result.getRangeByIndexes(0, 0, rowCount, columnCount).format = {
  font: { name: "Microsoft YaHei", size: 9, color: "#263238" },
  verticalAlignment: "top",
  rowHeight: 36,
};
result.getRangeByIndexes(0, 0, 1, columnCount).format = {
  fill: "#24465F",
  font: { name: "Microsoft YaHei", size: 9, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  rowHeight: 38,
};

for (let index = 0; index < preferredColumns.length; index += 1) {
  const header = preferredColumns[index];
  const column = result.getRange(`${columnLetter(index)}:${columnLetter(index)}`);
  if (header === "微博正文") column.format.columnWidth = 78;
  else if (header === "最终判断依据") column.format.columnWidth = 45;
  else if (["源关键词", "强关联证据", "地域证据", "民族证据", "文化证据"].includes(header)) column.format.columnWidth = 28;
  else if (["微博ID", "用户ID", "原始链接"].includes(header)) column.format.columnWidth = 22;
  else if (header === "发布时间") column.format.columnWidth = 20;
  else if (header === "用户昵称") column.format.columnWidth = 20;
  else column.format.columnWidth = Math.min(20, Math.max(11, header.length + 3));
}

const table = result.tables.add(`A1:${lastColumn}${rowCount}`, true, "FinalScreeningTable");
table.style = "TableStyleMedium2";
table.showFilterButton = true;

for (const header of ["微博ID", "用户ID"]) {
  const index = preferredColumns.indexOf(header);
  const letter = columnLetter(index);
  result.getRange(`${letter}2:${letter}${rowCount}`).format.numberFormat = "@";
}
const conclusionIndex = preferredColumns.indexOf("最终结论");
const conclusionLetter = columnLetter(conclusionIndex);
const conclusionRange = result.getRange(`${conclusionLetter}2:${conclusionLetter}${rowCount}`);
conclusionRange.conditionalFormats.add("containsText", {
  text: "保留",
  format: { fill: "#DCEFE2", font: { color: "#245B35", bold: true } },
});
conclusionRange.conditionalFormats.add("containsText", {
  text: "排除",
  format: { fill: "#F7D9D6", font: { color: "#8A2B24", bold: true } },
});

summary.showGridLines = false;
summary.getRange("A1:F1").merge();
summary.getRange("A1").values = [["400条微博语义筛选结果"]];
summary.getRange("A1:F1").format = {
  fill: "#24465F",
  font: { name: "Microsoft YaHei", size: 16, bold: true, color: "#FFFFFF" },
  rowHeight: 40,
};
summary.getRange("A3:B3").values = [["指标", "结果"]];
summary.getRange("A4:A12").values = [
  ["总样本数"], ["最终保留"], ["最终排除"], ["自动保留样本数"], ["自动保留中最终保留"],
  ["自动保留中最终排除"], ["自动规则样本通过率"], ["待复核中最终保留"], ["待复核样本相关率"],
];
summary.getRange("B4:B12").values = [
  [summaryData["总样本数"]], [summaryData["最终保留"]], [summaryData["最终排除"]], [summaryData["自动保留样本数"]],
  [summaryData["自动保留中最终保留"]], [summaryData["自动保留中最终排除"]], [summaryData["自动规则样本通过率"]],
  [summaryData["待复核中最终保留"]], [summaryData["待复核样本相关率"]],
];
summary.getRange("A3:B12").format = {
  font: { name: "Microsoft YaHei", size: 10, color: "#263238" },
  borders: { preset: "inside", style: "thin", color: "#C7D5DD" },
};
summary.getRange("A3:B3").format = { fill: "#2F7D75", font: { bold: true, color: "#FFFFFF" } };
summary.getRange("B10:B10").format.numberFormat = "0.0%";
summary.getRange("B12:B12").format.numberFormat = "0.0%";
summary.getRange("D3:F3").merge();
summary.getRange("D3").values = [["使用说明"]];
summary.getRange("D3:F3").format = { fill: "#F0C96A", font: { bold: true, color: "#553E08" } };
summary.getRange("D4:F9").merge();
summary.getRange("D4").values = [[
  "最终结果已经完成二选一判断，不再需要填写。后续应根据本次语义筛选结果优化全量规则，再重新生成相关微博与核心用户。标注方式为Codex语义筛选，不等同于人工双人标注，写作时必须如实说明。",
]];
summary.getRange("D4:F9").format = {
  fill: "#FFF7E3",
  font: { name: "Microsoft YaHei", size: 10, color: "#553E08" },
  wrapText: true,
  verticalAlignment: "top",
};
summary.getRange("A:A").format.columnWidth = 28;
summary.getRange("B:B").format.columnWidth = 18;
summary.getRange("C:C").format.columnWidth = 4;
summary.getRange("D:F").format.columnWidth = 26;

const inspectResult = await workbook.inspect({
  kind: "table",
  sheetId: "最终筛选结果",
  range: "A1:N18",
  include: "values,formulas",
  tableMaxRows: 18,
  tableMaxCols: 14,
  maxChars: 14000,
});
console.log(inspectResult.ndjson);

for (const [sheetName, range] of [["最终筛选结果", "A1:N18"], ["统计说明", "A1:F12"]]) {
  const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
  await fs.writeFile(path.join(previewDir, `${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(JSON.stringify({ outputPath, sheets: ["最终筛选结果", "统计说明"] }, null, 2));
