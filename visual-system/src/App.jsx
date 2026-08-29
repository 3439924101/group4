import { useEffect, useMemo, useRef, useState } from "react";
import * as echarts from "echarts";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CircleDot,
  Database,
  Download,
  ExternalLink,
  FileText,
  Filter,
  GitBranch,
  Info,
  LayoutDashboard,
  Layers3,
  Menu,
  Network,
  MessageSquareText,
  RotateCcw,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  UserRoundSearch,
  Users,
  X,
} from "lucide-react";
import data from "./data/dashboard.json";

const COLORS = ["#168176", "#d45d42", "#d39b2a", "#5278a3", "#7967a8", "#4f8c57"];
const GRID = { left: 58, right: 24, top: 42, bottom: 42 };
const STAT_ICONS = { teal: Database, coral: MessageSquareText, gold: Users, blue: GitBranch };
const TOPICS = ["民族节庆", "非遗技艺", "民族饮食", "民族文化景点", "民族歌舞民俗"];
const DEFAULT_FILTERS = { year: "all", topic: "all", cluster: "all", region: "all" };

const NAV_ITEMS = [
  { id: "overview", label: "综合总览", icon: LayoutDashboard },
  { id: "pipeline", label: "数据处理", icon: Database },
  { id: "audit", label: "筛选审计", icon: ShieldCheck },
  { id: "content", label: "内容传播", icon: MessageSquareText },
  { id: "clusters", label: "用户聚类", icon: Layers3 },
  { id: "network", label: "关系网络", icon: Network },
  { id: "users", label: "用户明细", icon: Users },
  { id: "cases", label: "典型案例", icon: UserRoundSearch },
  { id: "method", label: "方法说明", icon: FileText },
];

const PAGE_TITLES = {
  overview: ["综合总览", "从原始采集记录到核心传播用户的整体数据画像"],
  pipeline: ["数据处理", "历史微博数据导入、去重、主题筛选与结构化存储"],
  audit: ["筛选审计", "追溯候选微博的自动保留、待复核与规则证据"],
  content: ["内容传播", "从时间、主题、关键词和互动表现观察文化内容传播"],
  clusters: ["用户聚类", "基于用户属性、内容兴趣与互动行为的多视图分群"],
  network: ["关系网络", "核心用户之间的互动关系与群体连接结构"],
  users: ["用户明细", "检索、筛选并比较1,505名核心研究对象"],
  cases: ["典型案例", "围绕代表用户和文化主题形成可复核的案例链条"],
  method: ["方法说明", "研究口径、特征体系、结果边界与使用说明"],
};

function formatNumber(value) {
  return new Intl.NumberFormat("zh-CN").format(value ?? 0);
}

function compactNumber(value) {
  if (value >= 100000000) return `${(value / 100000000).toFixed(1)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(value >= 100000 ? 0 : 1)}万`;
  return formatNumber(value);
}

function percent(value, digits = 1) {
  return `${((value ?? 0) * 100).toFixed(digits)}%`;
}

function downloadCsv(filename, rows) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const escape = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = `\uFEFF${headers.map(escape).join(",")}\n${rows.map((row) => headers.map((header) => escape(row[header])).join(",")).join("\n")}`;
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function Chart({ option, height = 320, className = "", onClick, downloadName }) {
  const ref = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (!ref.current) return undefined;
    const chart = echarts.init(ref.current, null, { renderer: "canvas" });
    chartRef.current = chart;
    const tooltipText = { color: "#263431", fontSize: 11, ...option.tooltip?.textStyle };
    const themedOption = {
      animationDuration: 450,
      animationEasing: "cubicOut",
      textStyle: { fontFamily: '"Microsoft YaHei", "PingFang SC", sans-serif', color: "#586562", ...option.textStyle },
      ...option,
      ...(option.tooltip ? {
        tooltip: {
          backgroundColor: "rgba(255,255,255,.98)", borderColor: "#d9e3df", borderWidth: 1,
          extraCssText: "box-shadow:0 8px 24px rgba(20,35,31,.12);border-radius:6px;", ...option.tooltip, textStyle: tooltipText,
        },
      } : {}),
    };
    chart.setOption(themedOption, true);
    if (onClick) chart.on("click", onClick);
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      chart.dispose();
      chartRef.current = null;
    };
  }, [option, onClick]);

  const download = () => {
    if (!chartRef.current) return;
    const link = document.createElement("a");
    link.href = chartRef.current.getDataURL({ pixelRatio: 2, backgroundColor: "#ffffff" });
    link.download = `${downloadName || "chart"}.png`;
    link.click();
  };

  return <div className="chart-wrap">{downloadName && <button className="chart-download" onClick={download} title="下载图表PNG"><Download size={15} /></button>}<div ref={ref} className={`chart ${className}`} style={{ height }} /></div>;
}

function Panel({ title, subtitle, action, children, className = "" }) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <div>
          <h3>{title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

function Stat({ label, value, detail, tone = "teal" }) {
  const Icon = STAT_ICONS[tone] || Activity;
  return (
    <div className={`stat stat-${tone}`}>
      <div className="stat-heading"><span>{label}</span><div className="stat-icon"><Icon size={17} /></div></div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}

function Badge({ children, tone = "neutral" }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

function EmptyState({ children }) {
  return (
    <div className="empty-state">
      <Info size={18} />
      <span>{children}</span>
    </div>
  );
}

function GlobalFilterBar({ filters, setFilters, posts, users }) {
  const years = useMemo(() => [...new Set(data.allPosts.map((post) => post.year).filter(Boolean))].sort((a, b) => b - a), []);
  const activeCount = Object.values(filters).filter((value) => value !== "all").length;
  const update = (key, value) => setFilters((current) => ({ ...current, [key]: value }));

  return (
    <section className="global-filter-bar">
      <div className="filter-summary"><div className="filter-icon"><Filter size={17} /></div><div><strong>当前研究子集</strong><span>{formatNumber(posts.length)} 条微博 · {formatNumber(users.length)} 名核心用户</span></div></div>
      <div className="global-filter-controls">
        <label><span>年份</span><select value={filters.year} onChange={(event) => update("year", event.target.value)}><option value="all">全部年份</option>{years.map((year) => <option value={year} key={year}>{year}</option>)}</select></label>
        <label><span>文化主题</span><select value={filters.topic} onChange={(event) => update("topic", event.target.value)}><option value="all">全部主题</option>{TOPICS.map((topic) => <option value={topic} key={topic}>{topic}</option>)}</select></label>
        <label><span>用户群体</span><select value={filters.cluster} onChange={(event) => update("cluster", event.target.value)}><option value="all">全部群体</option>{Object.entries(data.clusterModels.k3.names).map(([id, name]) => <option value={id} key={id}>{name}</option>)}<option value="0">未进入核心样本</option></select></label>
        <label><span>地域类型</span><select value={filters.region} onChange={(event) => update("region", event.target.value)}><option value="all">全部地域</option>{data.regions.map((item) => <option value={item.name} key={item.name}>{item.name}</option>)}</select></label>
      </div>
      <button className="filter-reset" disabled={!activeCount} onClick={() => setFilters(DEFAULT_FILTERS)} title="重置筛选"><RotateCcw size={15} /><span>重置{activeCount ? ` ${activeCount}` : ""}</span></button>
    </section>
  );
}

function Overview({ analysis }) {
  const currentPosts = analysis?.posts || data.allPosts;
  const currentUsers = analysis?.users || data.users;
  const topicData = useMemo(() => TOPICS.map((name) => ({ name, value: currentPosts.filter((post) => post.topics.includes(name)).length })).sort((a, b) => b.value - a.value), [currentPosts]);
  const yearlyData = useMemo(() => {
    const counts = new Map();
    currentPosts.forEach((post) => { if (post.year) counts.set(post.year, (counts.get(post.year) || 0) + 1); });
    return [...counts].sort((a, b) => a[0] - b[0]).map(([name, value]) => ({ name: String(name), value }));
  }, [currentPosts]);
  const accountData = useMemo(() => {
    const counts = new Map();
    currentUsers.forEach((user) => counts.set(user.accountType, (counts.get(user.accountType) || 0) + 1));
    return [...counts].map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
  }, [currentUsers]);
  const currentUserIds = useMemo(() => new Set(currentUsers.map((user) => user.id)), [currentUsers]);
  const currentInternalEdges = useMemo(() => data.network.edges.filter((edge) => currentUserIds.has(edge.source) && currentUserIds.has(edge.target)).length, [currentUserIds]);
  const currentTopPosts = useMemo(() => [...currentPosts].sort((a, b) => (b.engagement || 0) - (a.engagement || 0)).slice(0, 8), [currentPosts]);
  const funnelOption = useMemo(
    () => ({
      color: [COLORS[0]],
      grid: { ...GRID, left: 98, right: 30 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", axisLabel: { formatter: compactNumber }, splitLine: { lineStyle: { color: "#e8ecea" } } },
      yAxis: { type: "category", inverse: true, data: data.screeningFunnel.map((item) => item.name), axisTick: { show: false }, axisLine: { show: false } },
      series: [
        {
          type: "bar",
          data: data.screeningFunnel.map((item, index) => ({ value: item.value, itemStyle: { color: COLORS[index % COLORS.length] } })),
          barWidth: 18,
          label: { show: true, position: "right", formatter: ({ value }) => compactNumber(value), color: "#354240" },
          itemStyle: { borderRadius: [0, 3, 3, 0] },
        },
      ],
    }),
    [],
  );

  const topicOption = useMemo(
    () => ({
      color: COLORS,
      grid: { ...GRID, left: 88 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
      yAxis: { type: "category", inverse: true, data: topicData.map((item) => item.name), axisTick: { show: false }, axisLine: { show: false } },
      series: [{ type: "bar", barWidth: 18, data: topicData.map((item, index) => ({ value: item.value, itemStyle: { color: COLORS[index] } })), label: { show: true, position: "right" }, itemStyle: { borderRadius: [0, 3, 3, 0] } }],
    }),
    [topicData],
  );

  const yearlyOption = useMemo(
    () => ({
      color: [COLORS[0]],
      grid: GRID,
      tooltip: { trigger: "axis" },
      xAxis: { type: "category", data: yearlyData.map((item) => item.name), boundaryGap: false, axisLabel: { interval: 1 } },
      yAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
      series: [{ type: "line", data: yearlyData.map((item) => item.value), smooth: 0.25, symbolSize: 6, lineStyle: { width: 3 }, areaStyle: { color: "rgba(22,129,118,.10)" } }],
    }),
    [yearlyData],
  );

  const accountOption = useMemo(
    () => ({
      color: COLORS,
      tooltip: { trigger: "item", formatter: "{b}<br/>{c}人 · {d}%" },
      legend: { type: "scroll", bottom: 0, left: "center" },
      series: [{ type: "pie", radius: [52, 88], center: ["50%", "43%"], itemStyle: { borderColor: "#fff", borderWidth: 2 }, label: { formatter: "{b}\n{d}%", fontSize: 11 }, data: accountData }],
    }),
    [accountData],
  );

  return (
    <>
      <div className="definition-band">
        <ShieldCheck size={20} />
        <div><strong>研究对象口径</strong><span>{data.meta.studyDefinition}</span></div>
        <Badge tone="teal">历史数据快照</Badge>
      </div>
      <div className="stats-grid">
        <Stat label="原始采集记录" value={compactNumber(data.stats.rawRows)} detail="多关键词采集，含重复" />
        <Stat label="主题相关微博" value={formatNumber(currentPosts.length)} detail={analysis?.active ? "当前筛选研究子集" : `${data.meta.dateRange.start} 至 ${data.meta.dateRange.end}`} tone="coral" />
        <Stat label="核心研究用户" value={formatNumber(currentUsers.length)} detail={analysis?.active ? "当前筛选涉及用户" : `候选用户 ${formatNumber(data.stats.candidateUsers)} 人`} tone="gold" />
        <Stat label="核心内部关系" value={formatNumber(currentInternalEdges)} detail={analysis?.active ? "当前用户子集内部有向边" : `${formatNumber(data.stats.connectedUsers)} 名非孤立用户`} tone="blue" />
      </div>
      <div className="two-column">
        <Panel title="数据筛选漏斗" subtitle="从原始记录逐步形成可建模样本"><Chart option={funnelOption} height={306} /></Panel>
        <Panel title="文化主题分布" subtitle="一条微博可同时命中多个主题"><Chart option={topicOption} height={306} /></Panel>
      </div>
      <div className="two-column unequal">
        <Panel title="相关微博年度分布" subtitle="展示现有历史数据的发布时间跨度"><Chart option={yearlyOption} height={312} /></Panel>
        <Panel title="核心用户账号类型" subtitle="机构、认证账号与普通用户构成"><Chart option={accountOption} height={312} /></Panel>
      </div>
      <Panel title="高互动相关微博" subtitle="按点赞、评论与转发之和排序的代表性内容">
        <div className="post-list">
          {currentTopPosts.map((post) => (
            <article className="post-row" key={post.id}>
              <div className="post-rank">{compactNumber(post.engagement)}</div>
              <div className="post-main">
                <div className="post-meta"><strong>{post.userName}</strong><span>{post.date}</span>{post.topics.slice(0, 2).map((topic) => <Badge key={topic}>{topic}</Badge>)}</div>
                <p>{post.text}</p>
              </div>
              <a className="icon-button" href={post.url} target="_blank" rel="noreferrer" title="打开微博原始链接"><ExternalLink size={17} /></a>
            </article>
          ))}
        </div>
      </Panel>
    </>
  );
}

function Pipeline() {
  const keywordOption = useMemo(() => ({
    color: [COLORS[0]],
    grid: { ...GRID, left: 106 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", inverse: true, data: data.sourceKeywords.slice(0, 12).map((item) => item.name), axisTick: { show: false }, axisLine: { show: false } },
    series: [{ type: "bar", data: data.sourceKeywords.slice(0, 12).map((item) => item.value), barWidth: 15, itemStyle: { borderRadius: [0, 3, 3, 0] } }],
  }), []);

  const regionOption = useMemo(() => ({
    color: COLORS,
    tooltip: { trigger: "item", formatter: "{b}<br/>{c}人 · {d}%" },
    legend: { type: "scroll", bottom: 0 },
    series: [{ type: "pie", radius: [48, 86], center: ["50%", "43%"], data: data.regions, itemStyle: { borderColor: "#fff", borderWidth: 2 }, label: { formatter: "{b}\n{d}%", fontSize: 11 } }],
  }), []);

  const screeningReasonOption = useMemo(() => ({
    color: [COLORS[1]], grid: { ...GRID, left: 155 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", inverse: true, data: data.dataQuality.reasons.slice(0, 10).map((item) => item.name), axisLabel: { width: 135, overflow: "truncate", fontSize: 10 }, axisLine: { show: false }, axisTick: { show: false } },
    series: [{ type: "bar", barWidth: 15, data: data.dataQuality.reasons.slice(0, 10).map((item) => item.value), itemStyle: { borderRadius: [0, 3, 3, 0] }, label: { show: true, position: "right", fontSize: 10 } }],
  }), []);
  const evidenceOption = useMemo(() => ({
    color: [COLORS[0]], grid: { ...GRID, left: 100 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", inverse: true, data: data.dataQuality.evidence["强关联证据"].slice(0, 10).map((item) => item.name), axisLine: { show: false }, axisTick: { show: false } },
    series: [{ type: "bar", barWidth: 15, data: data.dataQuality.evidence["强关联证据"].slice(0, 10).map((item) => item.value), itemStyle: { borderRadius: [0, 3, 3, 0] }, label: { show: true, position: "right", fontSize: 10 } }],
  }), []);

  const steps = [
    ["01", "历史数据导入", "读取微博正文、用户属性与互动关系表"],
    ["02", "去重与标准化", "按微博ID去重，统一时间、数值和缺失值"],
    ["03", "主题规则筛选", "民族、地域、文化证据联合判断并降级歧义项"],
    ["04", "研究对象形成", "保留明确参与话题传播的微博及其用户"],
    ["05", "特征与关系建模", "形成110字段用户特征和有向互动边"],
  ];

  return (
    <>
      <div className="pipeline-flow">
        {steps.map(([num, title, detail], index) => (
          <div className="pipeline-step" key={num}>
            <span>{num}</span><div><strong>{title}</strong><small>{detail}</small></div>
            {index < steps.length - 1 && <ArrowRight className="pipeline-arrow" size={18} />}
          </div>
        ))}
      </div>
      <div className="stats-grid compact">
        <Stat label="去重保留率" value={percent(data.stats.deduplicatedPosts / data.stats.rawRows)} detail={`${compactNumber(data.stats.deduplicatedPosts)} 条去重微博`} />
        <Stat label="候选命中率" value={percent(data.stats.candidatePosts / data.stats.deduplicatedPosts)} detail={`${formatNumber(data.stats.candidatePosts)} 条候选微博`} tone="coral" />
        <Stat label="规则自动保留" value={percent(data.stats.retainedPosts / data.stats.candidatePosts)} detail="其余样本进入待复核区" tone="gold" />
        <Stat label="最终用户规模" value={formatNumber(data.stats.coreUsers)} detail="重复参与与高置信单次参与者" tone="blue" />
      </div>
      <Panel title="结构化数据文件" subtitle="系统页面直接读取的核心分析表">
        <div className="table-wrap">
          <table><thead><tr><th>文件</th><th>记录数</th><th>主要用途</th><th>状态</th></tr></thead>
            <tbody>{data.files.map((file) => <tr key={file.name}><td className="mono">{file.name}</td><td>{formatNumber(file.records)}</td><td>{file.purpose}</td><td><Badge tone="green"><CheckCircle2 size={13} />已载入</Badge></td></tr>)}</tbody>
          </table>
        </div>
      </Panel>
      <div className="two-column">
        <Panel title="源关键词分布" subtitle="自动保留微博的主要采集入口"><Chart option={keywordOption} height={380} /></Panel>
        <Panel title="核心用户地域类型" subtitle="按IP与用户资料形成的粗粒度地域分类"><Chart option={regionOption} height={380} /></Panel>
      </div>
      <div className="two-column">
        <Panel title="自动保留原因" subtitle="规则系统给出的主要保留依据"><Chart option={screeningReasonOption} height={390} downloadName="自动保留原因" /></Panel>
        <Panel title="强关联证据词" subtitle="自动保留微博中出现频率较高的直接文化证据"><Chart option={evidenceOption} height={390} downloadName="强关联证据词" /></Panel>
      </div>
      <Panel title="数据边界与质量说明" subtitle="用于报告中如实交代数据来源和限制">
        <div className="note-grid">
          {data.notes.map((note, index) => <div className="note-item" key={note}><span>{index + 1}</span><p>{note}</p></div>)}
        </div>
      </Panel>
    </>
  );
}

function AuditView() {
  const [group, setGroup] = useState("all");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(data.screeningAudit.samples[0]);
  const outcomes = data.screeningAudit.outcomes;
  const samples = useMemo(() => data.screeningAudit.samples.filter((sample) => {
    const matchesGroup = group === "all" || sample.group === group;
    const needle = query.trim().toLowerCase();
    return matchesGroup && (!needle || `${sample.userName} ${sample.text} ${sample.keyword} ${sample.reason} ${sample.strongEvidence}`.toLowerCase().includes(needle));
  }), [group, query]);
  const outcomeOption = useMemo(() => ({
    color: [COLORS[0], COLORS[3], COLORS[2]],
    tooltip: { trigger: "item", formatter: "{b}<br/>{c}条 · {d}%" },
    legend: { bottom: 0, left: "center" },
    series: [{ type: "pie", radius: [58, 92], center: ["50%", "43%"], itemStyle: { borderColor: "#fff", borderWidth: 3 }, label: { formatter: "{b}\n{d}%", fontSize: 10 }, data: outcomes }],
  }), [outcomes]);
  const reasonOption = useMemo(() => ({
    color: [COLORS[1]], grid: { ...GRID, left: 190 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", inverse: true, data: data.screeningAudit.reasons.map((item) => item.name), axisLabel: { width: 174, overflow: "truncate", fontSize: 9 }, axisTick: { show: false }, axisLine: { show: false } },
    series: [{ type: "bar", barWidth: 15, data: data.screeningAudit.reasons.map((item) => item.value), itemStyle: { borderRadius: [0, 3, 3, 0] }, label: { show: true, position: "right", formatter: ({ value }) => compactNumber(value), fontSize: 9 } }],
  }), []);
  const evidence = selected ? [
    ["强关联", selected.strongEvidence], ["地域", selected.geoEvidence], ["民族", selected.ethnicEvidence],
    ["文化", selected.cultureEvidence], ["负向", selected.negativeEvidence],
  ].filter(([, value]) => value) : [];

  return (
    <>
      <div className="stats-grid compact">
        <Stat label="原始采集记录" value={compactNumber(data.stats.rawRows)} detail="多关键词采集，包含重复" />
        <Stat label="去重独立微博" value={compactNumber(data.stats.deduplicatedPosts)} detail={`${percent(data.stats.deduplicatedPosts / data.stats.rawRows)} 原始保留率`} tone="coral" />
        <Stat label="高可信自动保留" value={formatNumber(data.stats.retainedPosts)} detail={`${percent(data.stats.retainedPosts / data.stats.candidatePosts)} 候选保留率`} tone="gold" />
        <Stat label="待人工复核" value={formatNumber(data.stats.pendingPosts)} detail="保留在复核区，并非直接删除" tone="blue" />
      </div>
      <section className="audit-branch">
        <div><span>01</span><strong>去重微博</strong><b>{formatNumber(data.stats.deduplicatedPosts)}</b></div><ChevronRight size={18} />
        <div><span>02</span><strong>候选微博</strong><b>{formatNumber(data.stats.candidatePosts)}</b></div><div className="branch-fork"><GitBranch size={22} /></div>
        <div className="branch-outcomes"><div className="retained"><span>高可信自动保留</span><strong>{formatNumber(data.stats.retainedPosts)}</strong></div><div className="pending"><span>待人工复核</span><strong>{formatNumber(data.stats.pendingPosts)}</strong></div></div>
      </section>
      <div className="two-column unequal">
        <Panel title="候选微博分流结果" subtitle="候选微博由两类自动保留规则和一个待复核区组成"><Chart option={outcomeOption} height={380} downloadName="候选微博分流结果" /></Panel>
        <Panel title="筛选原因分布" subtitle="宽泛或证据不足的候选内容占待复核区主体"><Chart option={reasonOption} height={380} downloadName="筛选原因分布" /></Panel>
      </div>
      <Panel title="自动筛选规则" subtitle="系统追求高精度自动保留，不把所有候选命中都直接视为研究样本">
        <div className="audit-rules">
          <article><span>R1</span><div><strong>明确文化短语</strong><p>命中“黎锦”“黎族非遗”“海南三月三”等强关联表达。</p></div></article>
          <article><span>R2</span><div><strong>组合条件</strong><p>正文同时具有海南地域、黎族或苗族对象、文化旅游证据。</p></div></article>
          <article><span>R3</span><div><strong>歧义降级</strong><p>只出现“民族”“非遗”“景点”“美食”等宽泛词时进入待复核区。</p></div></article>
          <article><span>R4</span><div><strong>负向规则</strong><p>人名、影视角色或地点误匹配等内容不会进入高可信集合。</p></div></article>
        </div>
      </Panel>
      <div className="audit-workbench">
        <Panel title="审计样本" subtitle={`展示200条分层代表样本；当前匹配 ${samples.length} 条`} action={<div className="segmented compact-segmented"><button className={group === "all" ? "active" : ""} onClick={() => setGroup("all")}>全部</button><button className={group === "高可信保留" ? "active" : ""} onClick={() => setGroup("高可信保留")}>高可信</button><button className={group === "待人工复核" ? "active" : ""} onClick={() => setGroup("待人工复核")}>待复核</button></div>}>
          <label className="audit-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索正文、用户、关键词或证据" /></label>
          <div className="audit-sample-list">{samples.slice(0, 30).map((sample) => <button className={selected?.id === sample.id ? "active" : ""} key={`${sample.group}-${sample.id}`} onClick={() => setSelected(sample)}><Badge tone={sample.group === "高可信保留" ? "green" : "neutral"}>{sample.group}</Badge><strong>{sample.userName}</strong><p>{sample.text}</p><span>{sample.date} · 得分 {sample.score}</span></button>)}</div>
        </Panel>
        <aside className="audit-detail">
          <div className="panel-heading"><div><h3>证据详情</h3><p>点击左侧样本查看规则依据</p></div><ShieldCheck size={18} /></div>
          {selected ? <div className="audit-detail-body"><div className="audit-detail-head"><Badge tone={selected.group === "高可信保留" ? "green" : "neutral"}>{selected.status}</Badge><strong>{selected.userName}</strong><span>{selected.date}</span></div><p>{selected.text}</p><dl><div><dt>筛选原因</dt><dd>{selected.reason}</dd></div><div><dt>源关键词</dt><dd>{selected.keyword || "—"}</dd></div><div><dt>主题类别</dt><dd>{selected.topics.join(" · ") || "—"}</dd></div><div><dt>筛选得分</dt><dd>{selected.score}</dd></div><div><dt>重复采集</dt><dd>{selected.duplicateRows} 行</dd></div></dl><div className="evidence-tags">{evidence.length ? evidence.map(([label, value]) => <span key={label}><b>{label}</b>{value}</span>) : <span><b>证据</b>仅命中宽泛候选词</span>}</div>{selected.url && <a className="text-button" href={selected.url} target="_blank" rel="noreferrer"><ExternalLink size={14} />查看原始微博</a>}</div> : <EmptyState>请选择一条审计样本。</EmptyState>}
        </aside>
      </div>
    </>
  );
}

function deriveContentAnalytics(posts) {
  const topicYear = new Map();
  const topicTotals = new Map(TOPICS.map((topic) => [topic, 0]));
  const keywordCounts = new Map();
  const hashtagCounts = new Map();
  const topicPairs = new Map();
  const yearCounts = new Map();
  posts.forEach((post) => {
    if (post.year) yearCounts.set(post.year, (yearCounts.get(post.year) || 0) + 1);
    post.topics.forEach((topic) => {
      topicTotals.set(topic, (topicTotals.get(topic) || 0) + 1);
      if (post.year) topicYear.set(`${post.year}::${topic}`, (topicYear.get(`${post.year}::${topic}`) || 0) + 1);
    });
    for (let left = 0; left < post.topics.length; left += 1) for (let right = left + 1; right < post.topics.length; right += 1) {
      const pair = [post.topics[left], post.topics[right]].sort();
      topicPairs.set(pair.join("::"), (topicPairs.get(pair.join("::")) || 0) + 1);
    }
    [...new Set(String(post.keyword || "").split(/[|,，]/).map((item) => item.trim()).filter(Boolean))].forEach((keyword) => keywordCounts.set(keyword, (keywordCounts.get(keyword) || 0) + 1));
    for (const match of String(post.text || "").matchAll(/#([^#]{2,40})#/g)) hashtagCounts.set(match[1], (hashtagCounts.get(match[1]) || 0) + 1);
  });
  const years = [...yearCounts.keys()].sort((a, b) => a - b).map(String);
  const keywords = [...keywordCounts].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([name]) => name);
  const keywordTopics = [];
  const keywordTopicCounts = new Map();
  posts.forEach((post) => {
    const tokens = new Set(String(post.keyword || "").split(/[|,，]/).map((item) => item.trim()).filter(Boolean));
    keywords.forEach((keyword) => { if (tokens.has(keyword)) post.topics.forEach((topic) => keywordTopicCounts.set(`${keyword}::${topic}`, (keywordTopicCounts.get(`${keyword}::${topic}`) || 0) + 1)); });
  });
  keywords.forEach((keyword) => TOPICS.forEach((topic) => keywordTopics.push({ keyword, topic, value: keywordTopicCounts.get(`${keyword}::${topic}`) || 0 })));

  const groups = [...new Set(posts.map((post) => post.clusterName))];
  const topicGroupCounts = new Map();
  posts.forEach((post) => post.topics.forEach((topic) => topicGroupCounts.set(`${topic}::${post.clusterName}`, (topicGroupCounts.get(`${topic}::${post.clusterName}`) || 0) + 1)));
  const sankeyNodes = [
    ...keywords.map((name) => ({ name: `关键词::${name}`, label: name, level: 0 })),
    ...TOPICS.map((name) => ({ name: `主题::${name}`, label: name, level: 1 })),
    ...groups.map((name) => ({ name: `群体::${name}`, label: name, level: 2 })),
  ];
  const sankeyLinks = [
    ...keywordTopics.filter((item) => item.value).map((item) => ({ source: `关键词::${item.keyword}`, target: `主题::${item.topic}`, value: item.value })),
    ...TOPICS.flatMap((topic) => groups.map((group) => ({ source: `主题::${topic}`, target: `群体::${group}`, value: topicGroupCounts.get(`${topic}::${group}`) || 0 }))).filter((item) => item.value),
  ];
  return {
    years,
    yearly: years.map((year) => ({ name: year, value: yearCounts.get(Number(year)) || 0 })),
    topicYears: years.flatMap((year) => TOPICS.map((topic) => ({ year, topic, value: topicYear.get(`${year}::${topic}`) || 0 }))),
    keywordTopics,
    hashtags: [...hashtagCounts].sort((a, b) => b[1] - a[1]).slice(0, 25).map(([name, value]) => ({ name, value })),
    topicCooccurrence: [...topicPairs].map(([key, value]) => { const [source, target] = key.split("::"); return { source, target, value }; }),
    topicTotals: Object.fromEntries(topicTotals),
    topPostsByMetric: Object.fromEntries(["likes", "comments", "reposts"].map((metric) => [metric, [...posts].sort((a, b) => (b[metric] || 0) - (a[metric] || 0)).slice(0, 20)])),
    sankey: { nodes: sankeyNodes, links: sankeyLinks },
  };
}

function ContentView({ analysis }) {
  const [postMetric, setPostMetric] = useState("likes");
  const analytics = useMemo(() => deriveContentAnalytics(analysis?.posts || data.allPosts), [analysis?.posts]);
  const years = analytics.years.length ? analytics.years : ["—"];
  const topicNames = TOPICS;
  const keywords = [...new Set(analytics.keywordTopics.map((item) => item.keyword))];
  const metricLabels = { likes: "点赞", comments: "评论", reposts: "转发" };
  const peakYear = analytics.yearly.reduce((best, item) => item.value > best.value ? item : best, analytics.yearly[0] || { name: "—", value: 0 });

  const topicTrendOption = useMemo(() => ({
    color: COLORS,
    grid: { ...GRID, top: 62, right: 28 },
    tooltip: { trigger: "axis" },
    legend: { type: "scroll", top: 7 },
    xAxis: { type: "category", data: years, boundaryGap: false },
    yAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    series: topicNames.map((topic) => ({
      name: topic,
      type: "line",
      smooth: 0.24,
      symbolSize: 5,
      lineStyle: { width: 2.5 },
      data: years.map((year) => analytics.topicYears.find((item) => item.year === year && item.topic === topic)?.value ?? 0),
    })),
  }), [years, topicNames, analytics]);

  const topicHeatmapOption = useMemo(() => ({
    grid: { left: 96, right: 30, top: 24, bottom: 58 },
    tooltip: { formatter: ({ data: point }) => `${topicNames[point[1]]}<br/>${years[point[0]]}年：${point[2]}条` },
    xAxis: { type: "category", data: years, splitArea: { show: true }, axisLabel: { rotate: 35 } },
    yAxis: { type: "category", data: topicNames, splitArea: { show: true } },
    visualMap: { min: 0, max: Math.max(1, ...analytics.topicYears.map((item) => item.value)), calculable: true, orient: "horizontal", left: "center", bottom: 0, inRange: { color: ["#edf5f3", "#76b9ad", "#15796f"] } },
    series: [{ type: "heatmap", data: analytics.topicYears.map((item) => [years.indexOf(item.year), topicNames.indexOf(item.topic), item.value]), label: { show: false }, emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,.18)" } } }],
  }), [years, topicNames, analytics]);

  const keywordHeatmapOption = useMemo(() => ({
    grid: { left: 92, right: 22, top: 22, bottom: 48 },
    tooltip: { formatter: ({ data: point }) => `${keywords[point[1]]} → ${topicNames[point[0]]}<br/>${point[2]}条` },
    xAxis: { type: "category", data: topicNames, axisLabel: { rotate: 25, fontSize: 10 }, splitArea: { show: true } },
    yAxis: { type: "category", data: keywords, axisLabel: { fontSize: 10 }, splitArea: { show: true } },
    visualMap: { show: false, min: 0, max: Math.max(1, ...analytics.keywordTopics.map((item) => item.value)), inRange: { color: ["#f3f6f5", "#f0b09f", "#c64d35"] } },
    series: [{ type: "heatmap", data: analytics.keywordTopics.map((item) => [topicNames.indexOf(item.topic), keywords.indexOf(item.keyword), item.value]), label: { show: false } }],
  }), [keywords, topicNames, analytics]);

  const hashtagOption = useMemo(() => ({
    color: [COLORS[2]],
    grid: { ...GRID, left: 138 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", inverse: true, data: analytics.hashtags.slice(0, 14).map((item) => item.name), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { width: 118, overflow: "truncate" } },
    series: [{ type: "bar", barWidth: 14, data: analytics.hashtags.slice(0, 14).map((item) => item.value), itemStyle: { borderRadius: [0, 3, 3, 0] }, label: { show: true, position: "right", fontSize: 10 } }],
  }), [analytics]);

  const topicTotals = analytics.topicTotals;
  const cooccurrenceOption = useMemo(() => ({
    color: COLORS,
    tooltip: { formatter: (item) => item.dataType === "edge" ? `共同出现 ${item.data.value} 次` : `${item.name}<br/>${topicTotals[item.name] ?? 0} 条` },
    series: [{
      type: "graph", layout: "circular", roam: true,
      data: topicNames.map((name, index) => ({ name, value: topicTotals[name] ?? 0, symbolSize: 26 + Math.sqrt(topicTotals[name] ?? 0) * .55, itemStyle: { color: COLORS[index % COLORS.length] }, label: { show: true, position: "bottom" } })),
      links: analytics.topicCooccurrence.map((item) => ({ ...item, lineStyle: { width: Math.max(1, Math.log2(item.value + 1)), opacity: .42, color: "source" } })),
      emphasis: { focus: "adjacency" }, lineStyle: { curveness: .12 },
    }],
  }), [analytics, topicNames]);

  const sankeyOption = useMemo(() => ({
    tooltip: { trigger: "item", triggerOn: "mousemove", formatter: (item) => item.dataType === "edge" ? `${item.data.source.split("::").at(-1)} → ${item.data.target.split("::").at(-1)}<br/>${formatNumber(item.data.value)} 次关联` : item.data.label },
    series: [{
      type: "sankey", left: 18, right: 22, top: 18, bottom: 18, nodeWidth: 15, nodeGap: 10, draggable: true,
      data: analytics.sankey.nodes,
      links: analytics.sankey.links,
      label: { formatter: ({ data: item }) => item.label, fontSize: 10, color: "#35423f" },
      lineStyle: { color: "source", curveness: .52, opacity: .3 },
      emphasis: { focus: "adjacency", lineStyle: { opacity: .65 } },
      levels: [
        { depth: 0, itemStyle: { color: COLORS[3] }, lineStyle: { color: "source" } },
        { depth: 1, itemStyle: { color: COLORS[2] }, lineStyle: { color: "source" } },
        { depth: 2, itemStyle: { color: COLORS[0] }, lineStyle: { color: "source" } },
      ],
    }],
  }), [analytics]);

  const rankedPosts = analytics.topPostsByMetric[postMetric];
  const mostTopic = Object.entries(topicTotals).sort((a, b) => b[1] - a[1])[0] || ["—", 0];

  return (
    <>
      <div className="stats-grid compact">
        <Stat label="内容时间跨度" value={`${years[0]}—${years.at(-1)}`} detail="历史数据快照" />
        <Stat label="传播高峰年份" value={peakYear.name} detail={`${formatNumber(peakYear.value)} 条相关微博`} tone="coral" />
        <Stat label="最多主题" value={mostTopic[0]} detail={`${formatNumber(mostTopic[1])} 次主题命中`} tone="gold" />
        <Stat label="热门话题标签" value={`#${analytics.hashtags[0]?.name || "—"}#`} detail={`${formatNumber(analytics.hashtags[0]?.value)} 次出现`} tone="blue" />
      </div>
      <Panel title="文化主题年度趋势" subtitle="同一条微博可同时计入多个文化主题"><Chart option={topicTrendOption} height={360} downloadName="文化主题年度趋势" /></Panel>
      <Panel title="关键词—文化主题—用户群体传播路径" subtitle="从采集入口追踪内容主题及其主要传播群体；连线宽度表示关联次数"><Chart option={sankeyOption} height={470} downloadName="关键词主题群体传播路径" /></Panel>
      <div className="two-column unequal">
        <Panel title="年份×主题热力图" subtitle="颜色越深表示该主题在当年出现越多"><Chart option={topicHeatmapOption} height={390} downloadName="年份主题热力图" /></Panel>
        <Panel title="热门话题标签" subtitle="从微博正文中的#话题#结构提取"><Chart option={hashtagOption} height={390} downloadName="热门话题标签" /></Panel>
      </div>
      <div className="two-column">
        <Panel title="采集关键词与文化主题" subtitle="观察源关键词最终进入了哪些主题"><Chart option={keywordHeatmapOption} height={430} downloadName="关键词主题矩阵" /></Panel>
        <Panel title="主题共同出现网络" subtitle="连线表示两个主题在同一条微博中共同出现"><Chart option={cooccurrenceOption} height={430} downloadName="主题共同出现网络" /></Panel>
      </div>
      <Panel title="高互动内容排行" subtitle="分别查看高点赞、高评论和高转发微博" action={<div className="segmented compact-segmented"><button className={postMetric === "likes" ? "active" : ""} onClick={() => setPostMetric("likes")}>点赞</button><button className={postMetric === "comments" ? "active" : ""} onClick={() => setPostMetric("comments")}>评论</button><button className={postMetric === "reposts" ? "active" : ""} onClick={() => setPostMetric("reposts")}>转发</button></div>}>
        <div className="ranked-posts">
          {rankedPosts.slice(0, 10).map((post, index) => <article key={`${postMetric}-${post.id}`}><div className="rank-number">{index + 1}</div><div className="ranked-post-main"><div><strong>{post.userName}</strong><span>{post.date}</span>{post.topics.slice(0, 2).map((topic) => <Badge key={topic}>{topic}</Badge>)}</div><p>{post.text}</p></div><div className="rank-value"><strong>{compactNumber(post[postMetric])}</strong><span>{metricLabels[postMetric]}</span></div><a className="icon-button" href={post.url} target="_blank" rel="noreferrer" title="打开原始微博"><ExternalLink size={16} /></a></article>)}
        </div>
      </Panel>
    </>
  );
}

function ClusterView() {
  const [k, setK] = useState(3);
  const [boxMetric, setBoxMetric] = useState("粉丝数");
  const [profileCluster, setProfileCluster] = useState(1);
  const model = data.clusterModels[`k${k}`];
  const enhanced = data.clusterModels.k3;
  const metric = data.clusterModels.metrics.find((item) => item.k === k);

  const scatterOption = useMemo(() => ({
    color: COLORS,
    animationDuration: 450,
    grid: { ...GRID, right: 30 },
    tooltip: { formatter: ({ data: point }) => `<strong>${point[2]}</strong><br/>${point[3]}<br/>${point[4]}` },
    legend: { top: 4, right: 10 },
    xAxis: { name: "PCA1", nameLocation: "middle", nameGap: 30, splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { name: "PCA2", nameLocation: "middle", nameGap: 38, splitLine: { lineStyle: { color: "#e8ecea" } } },
    series: model.profiles.map((profile) => ({
      name: profile.name,
      type: "scatter",
      symbolSize: 7,
      emphasis: { focus: "series", scale: 1.5 },
      data: model.points.filter((point) => point.cluster === profile.cluster).map((point) => [point.x, point.y, point.name, point.accountType, point.region]),
    })),
  }), [model]);

  const metricOption = useMemo(() => ({
    color: [COLORS[0], COLORS[1]],
    grid: { ...GRID, top: 58 },
    tooltip: { trigger: "axis" },
    legend: { top: 5 },
    xAxis: { type: "category", data: data.clusterModels.metrics.map((item) => `K=${item.k}`) },
    yAxis: [
      { type: "value", name: "轮廓系数", min: 0, max: 0.24, splitLine: { lineStyle: { color: "#e8ecea" } } },
      { type: "value", name: "DBI", min: 1.5, max: 2.5, splitLine: { show: false } },
    ],
    series: [
      { name: "轮廓系数", type: "line", data: data.clusterModels.metrics.map((item) => item.silhouette), symbolSize: 7, lineStyle: { width: 3 } },
      { name: "DBI", type: "line", yAxisIndex: 1, data: data.clusterModels.metrics.map((item) => item.dbi), symbolSize: 7, lineStyle: { width: 3 } },
    ],
  }), []);

  const accountTypes = [...new Set(model.accountComposition.map((item) => item.name))];
  const compositionOption = useMemo(() => ({
    color: COLORS,
    grid: { ...GRID, left: 120, top: 58 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { type: "scroll", top: 5 },
    xAxis: { type: "value", stack: "total", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", data: model.profiles.map((profile) => profile.name), axisTick: { show: false }, axisLine: { show: false } },
    series: accountTypes.map((account) => ({
      name: account,
      type: "bar",
      stack: "total",
      barWidth: 24,
      data: model.profiles.map((profile) => model.accountComposition.find((item) => item.cluster === profile.cluster && item.name === account)?.value ?? 0),
    })),
  }), [model, accountTypes]);

  const benchmarkMetrics = [
    ["followers", "粉丝规模"], ["relatedPosts", "相关发文"], ["interactionRecords", "互动记录"],
    ["interactionObjects", "互动对象"], ["weightedInteractions", "互动强度"], ["degree", "网络连接"],
  ];
  const radarOption = useMemo(() => {
    const maxima = Object.fromEntries(benchmarkMetrics.map(([key]) => [key, Math.max(...enhanced.benchmarks.map((item) => item.values[key] || 0), 1)]));
    return {
      color: COLORS,
      tooltip: {}, legend: { bottom: 0 },
      radar: { center: ["50%", "47%"], radius: "62%", indicator: benchmarkMetrics.map(([, label]) => ({ name: label, max: 100 })), splitArea: { areaStyle: { color: ["#fbfcfc", "#f3f7f6"] } }, axisName: { color: "#596764", fontSize: 10 } },
      series: [{ type: "radar", data: enhanced.benchmarks.map((item) => ({ name: item.name, value: benchmarkMetrics.map(([key]) => Math.round(((item.values[key] || 0) / maxima[key]) * 100)), areaStyle: { opacity: .10 }, lineStyle: { width: 2.4 } })) }],
    };
  }, [enhanced]);

  const clusterTopicOption = useMemo(() => ({
    color: COLORS,
    grid: { ...GRID, top: 56, left: 84 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } }, legend: { top: 5 },
    xAxis: { type: "category", data: [...new Set(enhanced.topicComposition.map((item) => item.topic))], axisLabel: { rotate: 22 } },
    yAxis: { type: "value", name: "人均相关微博", splitLine: { lineStyle: { color: "#e8ecea" } } },
    series: enhanced.profiles.map((profile) => ({ name: profile.name, type: "bar", barMaxWidth: 24, data: enhanced.topicComposition.filter((item) => item.cluster === profile.cluster).map((item) => item.mean) })),
  }), [enhanced]);

  const boxplotOption = useMemo(() => ({
    color: [COLORS[0]],
    grid: { ...GRID, top: 30, left: 72 }, tooltip: { trigger: "item" },
    xAxis: { type: "category", data: enhanced.boxplots[boxMetric].map((item) => item.name), axisLabel: { interval: 0, fontSize: 10 } },
    yAxis: { type: "value", scale: true, splitLine: { lineStyle: { color: "#e8ecea" } }, axisLabel: { formatter: compactNumber } },
    series: [{ name: boxMetric, type: "boxplot", data: enhanced.boxplots[boxMetric].map((item, index) => ({ value: item.values, itemStyle: { color: `${COLORS[index]}33`, borderColor: COLORS[index], borderWidth: 2 } })) }],
  }), [enhanced, boxMetric]);

  const representatives = enhanced.representatives.filter((user) => user.cluster3 === profileCluster);
  const profilePosts = enhanced.topPosts[String(profileCluster)] || [];

  return (
    <>
      <div className="control-band">
        <div><strong>聚类结果口径</strong><span>{k === 2 ? "客观指标更优，结构更稳健" : "画像解释更细，适合系统展示与实践报告"}</span></div>
        <div className="segmented" role="group" aria-label="聚类数量">
          <button className={k === 2 ? "active" : ""} onClick={() => setK(2)}>K=2</button>
          <button className={k === 3 ? "active" : ""} onClick={() => setK(3)}>K=3</button>
        </div>
      </div>
      <div className="stats-grid compact">
        <Stat label="聚类数量" value={k} detail="KMeans三视图等权" />
        <Stat label="轮廓系数" value={metric.silhouette.toFixed(3)} detail="越高表示簇间分离更清晰" tone="coral" />
        <Stat label="CH指数" value={metric.ch.toFixed(1)} detail="用于比较同一数据的不同K" tone="gold" />
        <Stat label="随机种子稳定性" value={metric.seedStability.toFixed(3)} detail="需与子采样稳定性区分" tone="blue" />
      </div>
      <div className="cluster-cards">
        {model.profiles.map((profile, index) => (
          <article className="cluster-card" key={profile.cluster} style={{ "--cluster-color": COLORS[index] }}>
            <div className="cluster-title"><span>{profile.cluster}</span><div><h3>{profile.name}</h3><p>{formatNumber(profile.users)}人 · {percent(profile.share)}</p></div></div>
            <dl>
              <div><dt>主要账号</dt><dd>{profile.accountType}</dd></div>
              <div><dt>粉丝中位数</dt><dd>{compactNumber(profile.medianFollowers)}</dd></div>
              <div><dt>平均相关微博</dt><dd>{profile.meanPosts.toFixed(2)}</dd></div>
              <div><dt>互动记录中位数</dt><dd>{formatNumber(profile.medianInteractions)}</dd></div>
              <div><dt>网络非孤立占比</dt><dd>{percent(profile.connectedShare)}</dd></div>
            </dl>
          </article>
        ))}
      </div>
      <div className="two-column unequal">
        <Panel title="PCA二维投影" subtitle="用于观察群体分布，不代表原始特征只有两个维度"><Chart option={scatterOption} height={440} /></Panel>
        <Panel title="账号类型构成" subtitle="比较不同群体中的账号身份结构"><Chart option={compositionOption} height={440} /></Panel>
      </div>
      <Panel title="K值指标比较" subtitle="轮廓系数越高越好，DBI越低越好；K=2整体更占优"><Chart option={metricOption} height={340} /></Panel>
      {k === 3 && <>
        <div className="two-column">
          <Panel title="群体综合特征雷达" subtitle="各指标按三个群体中的最大均值归一化为100"><Chart option={radarOption} height={390} downloadName="群体综合特征雷达" /></Panel>
          <Panel title="群体文化主题偏好" subtitle="比较三个群体的人均主题相关微博数"><Chart option={clusterTopicOption} height={390} downloadName="群体文化主题偏好" /></Panel>
        </div>
        <Panel title="群体指标分布" subtitle="箱体显示四分位范围，避免只看平均值" action={<label className="panel-select"><span>比较指标</span><select value={boxMetric} onChange={(event) => setBoxMetric(event.target.value)}>{Object.keys(enhanced.boxplots).map((metricName) => <option key={metricName}>{metricName}</option>)}</select></label>}><Chart option={boxplotOption} height={340} downloadName={`群体${boxMetric}分布`} /></Panel>
        <Panel title="群体代表用户与代表内容" subtitle="代表用户按到聚类中心距离排序；代表内容按互动量排序" action={<div className="segmented profile-switch">{enhanced.profiles.map((profile) => <button key={profile.cluster} className={profileCluster === profile.cluster ? "active" : ""} onClick={() => setProfileCluster(profile.cluster)}>群体{profile.cluster}</button>)}</div>}>
          <div className="representative-layout">
            <div className="representative-users">
              <h4>{enhanced.names[profileCluster]} · 代表用户</h4>
              {representatives.map((user) => <div className="representative-user" key={user.id}><span>{user.rank}</span><div><strong>{user.name}</strong><small>{user.accountType} · {user.ip}</small></div><dl><div><dt>粉丝</dt><dd>{compactNumber(user.followers)}</dd></div><div><dt>相关微博</dt><dd>{user.relatedPosts}</dd></div></dl></div>)}
            </div>
            <div className="representative-posts">
              <h4>{enhanced.names[profileCluster]} · 高互动内容</h4>
              {profilePosts.slice(0, 6).map((post) => <article key={post.id}><div><strong>{post.userName}</strong><span>{post.date}</span></div><p>{post.text}</p><div className="representative-post-foot"><span>{post.topics.slice(0, 2).join(" · ")}</span><strong>{compactNumber(post.engagement)} 互动</strong></div></article>)}
            </div>
          </div>
        </Panel>
      </>}
      <div className="warning-band"><AlertTriangle size={18} /><span>系统默认展示K=3，是为了把高影响力机构传播者与核心互动型传播者区分开；正式结论仍同时报告K=2的客观指标优势。</span></div>
    </>
  );
}

function NetworkView({ analysis }) {
  const [cluster, setCluster] = useState("all");
  const [minimumWeight, setMinimumWeight] = useState(0);
  const [relationType, setRelationType] = useState("all");
  const [scope, setScope] = useState("all");
  const [selectedNode, setSelectedNode] = useState(null);
  const [focusUser, setFocusUser] = useState(null);
  const [rankingMetric, setRankingMetric] = useState("pageRank");

  const filtered = useMemo(() => {
    let nodes = cluster === "all" ? data.network.nodes : data.network.nodes.filter((node) => node.cluster === Number(cluster));
    if (analysis?.active) {
      const allowedIds = new Set(analysis.users.map((user) => user.id));
      nodes = nodes.filter((node) => allowedIds.has(node.id));
    }
    if (scope === "largest") nodes = nodes.filter((node) => node.componentSize === data.stats.largestComponent);
    const ids = new Set(nodes.map((node) => node.id));
    let edges = data.network.edges
      .map((edge) => ({ ...edge, displayWeight: relationType === "all" ? edge.weight : edge[relationType] }))
      .filter((edge) => ids.has(edge.source) && ids.has(edge.target) && (edge.displayWeight || 0) >= minimumWeight && (relationType === "all" || (edge[relationType] || 0) > 0));
    if (focusUser) {
      const egoIds = new Set([focusUser]);
      edges.forEach((edge) => { if (edge.source === focusUser || edge.target === focusUser) { egoIds.add(edge.source); egoIds.add(edge.target); } });
      nodes = nodes.filter((node) => egoIds.has(node.id));
      edges = edges.filter((edge) => egoIds.has(edge.source) && egoIds.has(edge.target));
    }
    const linkedIds = new Set(edges.flatMap((edge) => [edge.source, edge.target]));
    return { nodes: nodes.filter((node) => linkedIds.has(node.id)), edges };
  }, [analysis?.active, analysis?.users, cluster, minimumWeight, relationType, scope, focusUser]);

  const graphOption = useMemo(() => ({
    color: COLORS,
    animationDurationUpdate: 650,
    tooltip: {
      formatter: (item) => item.dataType === "node"
        ? `<strong>${item.data.name}</strong><br/>${item.data.clusterName}<br/>粉丝 ${compactNumber(item.data.followers)} · 邻居 ${item.data.degree}`
        : `加权强度 ${item.data.weight}<br/>记录 ${item.data.records}`,
    },
    legend: { top: 5, left: 10, data: ["低频个体参与者", "高影响力机构传播者", "核心互动型传播者"] },
    series: [{
      type: "graph",
      layout: "force",
      roam: true,
      draggable: true,
      categories: [1, 2, 3].map((id) => ({ name: data.clusterModels.k3.names[id] })),
      data: filtered.nodes.map((node) => ({
        ...node,
        category: node.cluster - 1,
        symbolSize: Math.max(7, Math.min(30, 7 + Math.log10((node.followers || 0) + 10) * 2.4 + (node.degree || 0) * 0.8)),
        label: {
          show: node.degree >= 9, formatter: node.name, fontSize: 9, color: "#34413e",
          backgroundColor: "rgba(255,255,255,.86)", padding: [2, 3], borderRadius: 2,
        },
        itemStyle: { borderColor: "#fff", borderWidth: 1.5, shadowBlur: node.degree >= 9 ? 7 : 0, shadowColor: "rgba(24,42,37,.12)" },
      })),
      links: filtered.edges.map((edge) => ({ ...edge, lineStyle: { width: Math.max(0.7, Math.min(4, Math.log2((edge.displayWeight || 1) + 1) * 0.65)), opacity: edge.reciprocal ? 0.58 : 0.24, curveness: edge.reciprocal ? 0.12 : 0.04 } })),
      force: { repulsion: 85, edgeLength: [35, 105], gravity: 0.06 },
      edgeSymbol: ["none", "arrow"],
      edgeSymbolSize: 5,
      labelLayout: { hideOverlap: true },
      emphasis: { focus: "adjacency", label: { show: true }, lineStyle: { opacity: 1, width: 3 } },
      lineStyle: { color: "source" },
    }],
  }), [filtered]);

  const onGraphClick = (params) => {
    if (params.dataType === "node") setSelectedNode(params.data);
  };

  const flowMetric = relationType === "all" ? "edges" : relationType;
  const flowNames = [1, 2, 3].map((id) => data.clusterModels.k3.names[id]);
  const flowOption = useMemo(() => ({
    grid: { left: 145, right: 50, top: 30, bottom: 70 },
    tooltip: { formatter: ({ data: point }) => `${flowNames[point[1]]} → ${flowNames[point[0]]}<br/>${point[2]} ${relationType === "all" ? "条关系" : "次记录"}` },
    xAxis: { type: "category", data: flowNames, axisLabel: { rotate: 18 }, splitArea: { show: true } },
    yAxis: { type: "category", data: flowNames, splitArea: { show: true } },
    visualMap: { min: 0, max: Math.max(...data.network.clusterFlows.map((item) => item[flowMetric] || 0), 1), calculable: true, orient: "horizontal", left: "center", bottom: 0, inRange: { color: ["#f1f6f5", "#78b9ad", "#146f67"] } },
    series: [{ type: "heatmap", data: data.network.clusterFlows.map((item) => [item.target - 1, item.source - 1, item[flowMetric] || 0]), label: { show: true, fontSize: 11 }, emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,.2)" } } }],
  }), [relationType, flowMetric]);

  const rankingLabels = { pageRank: "PageRank", degree: "总邻居数", inDegree: "入度", outDegree: "出度", followers: "粉丝数" };
  const ranking = data.network.rankings[rankingMetric];

  return (
    <>
      <div className="network-layout">
        <Panel title="核心用户互动关系图" subtitle="拖动节点、滚轮缩放，点击节点查看详情" className="network-panel" action={<div className="panel-actions">{focusUser && <button className="text-button" onClick={() => setFocusUser(null)}>退出一阶网络</button>}<Badge tone="teal">{filtered.nodes.length}节点 · {filtered.edges.length}边</Badge></div>}>
          <div className="network-controls">
            <label><span>群体</span><select value={cluster} onChange={(event) => setCluster(event.target.value)}><option value="all">全部群体</option><option value="1">低频个体参与者</option><option value="2">高影响力机构传播者</option><option value="3">核心互动型传播者</option></select></label>
            <label><span>关系类型</span><select value={relationType} onChange={(event) => { setRelationType(event.target.value); setMinimumWeight(0); }}><option value="all">全部加权关系</option><option value="likes">点赞关系</option><option value="comments">评论关系</option><option value="reposts">转发关系</option></select></label>
            <label><span>网络范围</span><select value={scope} onChange={(event) => { setScope(event.target.value); setFocusUser(null); }}><option value="all">全部非孤立用户</option><option value="largest">最大连通分量</option></select></label>
            <label><span>最小{relationType === "all" ? "关系强度" : "记录数"}</span><select value={minimumWeight} onChange={(event) => setMinimumWeight(Number(event.target.value))}><option value="0">不限</option><option value="1">1</option><option value="5">5</option><option value="10">10</option><option value="30">30</option></select></label>
          </div>
          {filtered.nodes.length ? <Chart option={graphOption} height={650} onClick={onGraphClick} downloadName="核心用户关系网络" /> : <EmptyState>当前筛选条件下没有可显示的内部关系。</EmptyState>}
        </Panel>
        <aside className="detail-panel">
          <div className="panel-heading"><div><h3>节点详情</h3><p>点击关系图中的用户</p></div><CircleDot size={18} /></div>
          {selectedNode ? (
            <div className="node-detail">
              <div className="node-avatar">{selectedNode.name.slice(0, 1)}</div>
              <h3>{selectedNode.name}</h3><Badge tone="teal">{selectedNode.clusterName}</Badge>
              <dl>
                <div><dt>账号类型</dt><dd>{selectedNode.accountType}</dd></div>
                <div><dt>粉丝数</dt><dd>{formatNumber(selectedNode.followers)}</dd></div>
                <div><dt>网络邻居数</dt><dd>{formatNumber(selectedNode.degree)}</dd></div>
                <div><dt>入度 / 出度</dt><dd>{selectedNode.inDegree} / {selectedNode.outDegree}</dd></div>
                <div><dt>连通分量规模</dt><dd>{selectedNode.componentSize}</dd></div>
                <div><dt>PageRank</dt><dd>{selectedNode.pageRank?.toFixed(6)}</dd></div>
                <div><dt>用户ID</dt><dd className="mono">{selectedNode.id}</dd></div>
              </dl>
              <button className="primary-button full-button" onClick={() => setFocusUser(selectedNode.id)}>查看一阶关系网络</button>
            </div>
          ) : <EmptyState>尚未选择用户节点。</EmptyState>}
          <div className="network-summary">
            <h4>网络概况</h4>
            <p><span>内部有向边</span><strong>{formatNumber(data.stats.internalEdges)}</strong></p>
            <p><span>非孤立用户</span><strong>{formatNumber(data.stats.connectedUsers)}</strong></p>
            <p><span>最大连通分量</span><strong>{formatNumber(data.stats.largestComponent)}</strong></p>
            <p><span>互惠有向边</span><strong>{formatNumber(data.stats.reciprocalEdges)}</strong></p>
          </div>
          <div className="network-ranking">
            <div className="ranking-heading"><h4>关键节点排行</h4><select value={rankingMetric} onChange={(event) => setRankingMetric(event.target.value)}>{Object.entries(rankingLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></div>
            <div className="ranking-list">
              {ranking.slice(0, 8).map((node, index) => (
                <button className={`ranking-item ${selectedNode?.id === node.id ? "active" : ""}`} key={`${rankingMetric}-${node.id}`} onClick={() => setSelectedNode(node)}>
                  <span className={`ranking-position ${index < 3 ? "top" : ""}`}>{index + 1}</span>
                  <span className="ranking-avatar" style={{ background: COLORS[node.cluster - 1] }}>{node.name.slice(0, 1)}</span>
                  <span className="ranking-user"><strong title={node.name}>{node.name}</strong><small>{node.clusterName}</small></span>
                  <span className="ranking-score"><strong>{rankingMetric === "pageRank" ? node.pageRank.toFixed(5) : compactNumber(node[rankingMetric])}</strong><small>{rankingLabels[rankingMetric]}</small></span>
                  <ChevronRight className="ranking-arrow" size={14} />
                </button>
              ))}
            </div>
          </div>
          <div className="inline-warning"><AlertTriangle size={16} /><span>1,246名核心用户在内部网络中孤立，关系图只作为聚类解释的补充证据。</span></div>
        </aside>
      </div>
      <Panel title="群体间关系流向矩阵" subtitle={`行表示关系发出群体，列表示关系接收群体；当前统计：${relationType === "all" ? "有向边数量" : `${relationType === "likes" ? "点赞" : relationType === "comments" ? "评论" : "转发"}记录数`}`}><Chart option={flowOption} height={390} downloadName="群体间关系流向矩阵" /></Panel>
    </>
  );
}

function UserDetailDrawer({ user, onClose }) {
  const benchmark = data.clusterModels.k3.benchmarks.find((item) => item.cluster === user.cluster3);
  const clusterTopics = data.clusterModels.k3.topicComposition.filter((item) => item.cluster === user.cluster3);
  const posts = data.userPosts[user.id] || [];
  const egoEdges = data.network.edges.filter((edge) => edge.source === user.id || edge.target === user.id);

  const topicOption = {
    color: [COLORS[user.cluster3 - 1], "#b7c2bf"],
    grid: { left: 92, right: 28, top: 38, bottom: 32 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } }, legend: { top: 4 },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    yAxis: { type: "category", data: Object.keys(user.topics), axisLabel: { fontSize: 10 } },
    series: [
      { name: "该用户", type: "bar", barMaxWidth: 14, data: Object.values(user.topics) },
      { name: "群体人均", type: "bar", barMaxWidth: 14, data: Object.keys(user.topics).map((topic) => clusterTopics.find((item) => item.topic === topic)?.mean ?? 0) },
    ],
  };
  const interactionOption = {
    color: [COLORS[0], COLORS[1], COLORS[2]], tooltip: { trigger: "item", formatter: "{b}<br/>{c} · {d}%" }, legend: { bottom: 0 },
    series: [{ type: "pie", radius: [42, 70], center: ["50%", "43%"], label: { formatter: "{b}\n{d}%", fontSize: 10 }, data: [{ name: "点赞", value: user.interactionTypes.likes }, { name: "评论", value: user.interactionTypes.comments }, { name: "转发", value: user.interactionTypes.reposts }] }],
  };
  const comparisons = [
    ["粉丝数", user.followers, benchmark.medians.followers], ["相关微博", user.relatedPosts, benchmark.medians.relatedPosts],
    ["互动记录", user.interactionRecords, benchmark.medians.interactionRecords], ["互动对象", user.interactionObjects, benchmark.medians.interactionObjects],
    ["加权互动", user.weightedInteractions, benchmark.medians.weightedInteractions], ["网络邻居", user.degree, benchmark.medians.degree],
  ];

  return <div className="drawer-layer"><button className="drawer-backdrop" onClick={onClose} aria-label="关闭用户详情" /><aside className="user-drawer">
    <div className="drawer-header"><div><span>用户深度画像</span><h2>{user.name}</h2><p className="mono">{user.id}</p></div><button className="icon-button" onClick={onClose} title="关闭"><X size={19} /></button></div>
    <div className="drawer-body">
      <div className="drawer-tags"><Badge tone={`cluster-${user.cluster3}`}>{user.cluster3Name}</Badge><Badge>{user.accountType}</Badge><Badge>{user.verified}</Badge></div>
      <dl className="user-facts"><div><dt>地域/IP</dt><dd>{user.region} · {user.ip}</dd></div><div><dt>粉丝 / 关注</dt><dd>{formatNumber(user.followers)} / {formatNumber(user.following)}</dd></div><div><dt>相关发文区间</dt><dd>{user.firstPostDate?.slice(0, 10)} — {user.lastPostDate?.slice(0, 10)}</dd></div><div><dt>样本层级</dt><dd>{user.sampleTier}</dd></div></dl>
      <section className="drawer-section"><h3>与所属群体中位数比较</h3><div className="comparison-grid">{comparisons.map(([label, value, median]) => <div key={label}><span>{label}</span><strong>{compactNumber(value)}</strong><small>群体中位数 {compactNumber(median)}</small><div><i style={{ width: `${Math.min(100, ((value || 0) / Math.max(value || 0, median || 1)) * 100)}%` }} /><b style={{ left: `${Math.min(96, ((median || 0) / Math.max(value || 0, median || 1)) * 100)}%` }} /></div></div>)}</div></section>
      <section className="drawer-section"><h3>文化主题参与</h3><Chart option={topicOption} height={280} /></section>
      <section className="drawer-section"><h3>对外互动类型</h3><Chart option={interactionOption} height={260} /></section>
      <section className="drawer-section"><h3>核心网络位置</h3><div className="drawer-metrics"><div><strong>{user.degree}</strong><span>总邻居</span></div><div><strong>{user.inDegree}</strong><span>入度</span></div><div><strong>{user.outDegree}</strong><span>出度</span></div><div><strong>{egoEdges.length}</strong><span>内部边</span></div></div><p className="section-note">PageRank {user.pageRank?.toFixed(6)} · 连通分量规模 {user.componentSize}</p></section>
      <section className="drawer-section"><h3>相关微博（{posts.length}）</h3><div className="drawer-posts">{posts.length ? posts.slice(0, 12).map((post) => <article key={post.id}><div><strong>{post.date}</strong><span>{post.topics.join(" · ")}</span></div><p>{post.text}</p><div><span>赞 {compactNumber(post.likes)} · 评 {compactNumber(post.comments)} · 转 {compactNumber(post.reposts)}</span><a href={post.url} target="_blank" rel="noreferrer"><ExternalLink size={14} /></a></div></article>) : <EmptyState>没有可展示的相关微博。</EmptyState>}</div></section>
    </div>
  </aside></div>;
}

function UsersView({ analysis }) {
  const [search, setSearch] = useState("");
  const [cluster, setCluster] = useState("all");
  const [account, setAccount] = useState("all");
  const [region, setRegion] = useState("all");
  const [page, setPage] = useState(1);
  const [selectedUser, setSelectedUser] = useState(null);
  const pageSize = 25;
  const accountTypes = data.accountTypes.map((item) => item.name);
  const regions = data.regions.map((item) => item.name);

  const filtered = useMemo(() => (analysis?.users || data.users).filter((user) => {
    const query = search.trim().toLowerCase();
    const matchesSearch = !query || user.name.toLowerCase().includes(query) || user.id.includes(query) || user.ip.toLowerCase().includes(query);
    const matchesCluster = cluster === "all" || user.cluster3 === Number(cluster);
    const matchesAccount = account === "all" || user.accountType === account;
    const matchesRegion = region === "all" || user.region === region;
    return matchesSearch && matchesCluster && matchesAccount && matchesRegion;
  }), [analysis?.users, search, cluster, account, region]);

  useEffect(() => setPage(1), [analysis?.users, search, cluster, account, region]);
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  const visible = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <><Panel title="核心用户检索" subtitle={`当前结果 ${formatNumber(filtered.length)} 人；点击任意一行查看完整画像`} action={<div className="panel-actions"><button className="text-button" onClick={() => downloadCsv("核心用户筛选结果.csv", filtered.map((user) => ({ 用户ID: user.id, 昵称: user.name, 群体: user.cluster3Name, 账号类型: user.accountType, 地域: user.region, IP: user.ip, 粉丝数: user.followers, 相关微博: user.relatedPosts, 互动记录: user.interactionRecords, 网络邻居: user.degree })))}><Download size={15} />导出CSV</button><Badge tone="teal">默认K=3画像</Badge></div>}>
      <div className="table-controls">
        <label className="search-box"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="搜索昵称、用户ID或IP" /></label>
        <label><SlidersHorizontal size={16} /><select value={cluster} onChange={(event) => setCluster(event.target.value)}><option value="all">全部群体</option><option value="1">低频个体参与者</option><option value="2">高影响力机构传播者</option><option value="3">核心互动型传播者</option></select></label>
        <label><UserRoundSearch size={16} /><select value={account} onChange={(event) => setAccount(event.target.value)}><option value="all">全部账号类型</option>{accountTypes.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label><CircleDot size={16} /><select value={region} onChange={(event) => setRegion(event.target.value)}><option value="all">全部地域</option>{regions.map((item) => <option key={item}>{item}</option>)}</select></label>
      </div>
      <div className="table-wrap user-table">
        <table><thead><tr><th>用户</th><th>群体</th><th>账号类型</th><th>地域/IP</th><th>粉丝数</th><th>相关微博</th><th>互动记录</th><th>网络度数</th></tr></thead>
          <tbody>{visible.map((user) => (
            <tr key={user.id} className="clickable-row" onClick={() => setSelectedUser(user)}>
              <td><div className="user-cell"><strong>{user.name}</strong><span>{user.id}</span></div></td>
              <td><Badge tone={`cluster-${user.cluster3}`}>{user.cluster3Name}</Badge></td>
              <td>{user.accountType}</td><td><div className="user-cell"><strong>{user.region}</strong><span>{user.ip}</span></div></td>
              <td className="numeric">{formatNumber(user.followers)}</td><td className="numeric">{formatNumber(user.relatedPosts)}</td><td className="numeric">{formatNumber(user.interactionRecords)}</td><td className="numeric">{formatNumber(user.degree)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <div className="pagination">
        <span>第 {page} / {pageCount} 页</span>
        <div><button className="icon-button" disabled={page === 1} onClick={() => setPage((value) => value - 1)} title="上一页"><ChevronLeft size={18} /></button><button className="icon-button" disabled={page === pageCount} onClick={() => setPage((value) => value + 1)} title="下一页"><ChevronRight size={18} /></button></div>
      </div>
    </Panel>{selectedUser && <UserDetailDrawer user={selectedUser} onClose={() => setSelectedUser(null)} />}</>
  );
}

function CasesView({ analysis }) {
  const [mode, setMode] = useState("user");
  const [selectedUserId, setSelectedUserId] = useState(data.clusterModels.k3.representatives[0]?.id);
  const [selectedTopic, setSelectedTopic] = useState(TOPICS[0]);
  const caseUsers = useMemo(() => {
    if (analysis?.active) return [...analysis.users].sort((a, b) => (b.weightedInteractions || 0) - (a.weightedInteractions || 0)).slice(0, 24);
    const seen = new Set();
    return data.clusterModels.k3.representatives.filter((user) => !seen.has(user.id) && seen.add(user.id));
  }, [analysis]);
  const selectedUser = caseUsers.find((user) => user.id === selectedUserId) || caseUsers[0] || data.users[0];
  const userPosts = data.userPosts[selectedUser?.id] || [];
  const egoEdges = data.network.edges.filter((edge) => edge.source === selectedUser?.id || edge.target === selectedUser?.id);
  const egoIds = new Set([selectedUser?.id, ...egoEdges.flatMap((edge) => [edge.source, edge.target])]);
  const egoNodes = data.network.nodes.filter((node) => egoIds.has(node.id));
  const userTopicOption = useMemo(() => ({
    color: [COLORS[(selectedUser?.cluster3 || 1) - 1]], grid: { ...GRID, left: 94 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } }, yAxis: { type: "category", data: TOPICS, axisTick: { show: false }, axisLine: { show: false } },
    series: [{ type: "bar", barWidth: 16, data: TOPICS.map((topic) => selectedUser?.topics?.[topic] || 0), itemStyle: { borderRadius: [0, 3, 3, 0] }, label: { show: true, position: "right" } }],
  }), [selectedUser]);
  const egoOption = useMemo(() => ({
    color: COLORS, tooltip: { formatter: ({ data: node }) => `<strong>${node.name}</strong><br/>${node.clusterName || ""}` },
    series: [{ type: "graph", layout: "force", roam: true, draggable: true, data: egoNodes.map((node) => ({ ...node, category: node.cluster - 1, symbolSize: node.id === selectedUser?.id ? 34 : 18, label: { show: true, fontSize: 9 }, itemStyle: { borderColor: "#fff", borderWidth: 2 } })), links: egoEdges, categories: [1, 2, 3].map((id) => ({ name: data.clusterModels.k3.names[id] })), lineStyle: { color: "source", opacity: .42, curveness: .1 }, force: { repulsion: 150, edgeLength: 85 }, emphasis: { focus: "adjacency" } }],
  }), [selectedUser, egoNodes, egoEdges]);

  const topicPosts = useMemo(() => (analysis?.posts || data.allPosts).filter((post) => post.topics.includes(selectedTopic)), [analysis?.posts, selectedTopic]);
  const topicYears = useMemo(() => {
    const counts = new Map(); topicPosts.forEach((post) => counts.set(post.year, (counts.get(post.year) || 0) + 1));
    return [...counts].filter(([year]) => year).sort((a, b) => a[0] - b[0]);
  }, [topicPosts]);
  const topicUsers = useMemo(() => {
    const groups = new Map();
    topicPosts.forEach((post) => { const current = groups.get(post.userId) || { id: post.userId, name: post.userName, posts: 0, engagement: 0, clusterName: post.clusterName }; current.posts += 1; current.engagement += post.engagement || 0; groups.set(post.userId, current); });
    return [...groups.values()].sort((a, b) => b.posts - a.posts || b.engagement - a.engagement).slice(0, 10);
  }, [topicPosts]);
  const topicTrendOption = useMemo(() => ({
    color: [COLORS[0]], grid: GRID, tooltip: { trigger: "axis" }, xAxis: { type: "category", data: topicYears.map(([year]) => year), boundaryGap: false }, yAxis: { type: "value", splitLine: { lineStyle: { color: "#e8ecea" } } },
    series: [{ type: "line", smooth: .25, symbolSize: 6, lineStyle: { width: 3 }, areaStyle: { color: "rgba(20,126,115,.10)" }, data: topicYears.map(([, value]) => value) }],
  }), [topicYears]);
  const topicClusterOption = useMemo(() => {
    const counts = new Map(); topicPosts.forEach((post) => counts.set(post.clusterName, (counts.get(post.clusterName) || 0) + 1));
    return { color: [...COLORS, "#98a4a1"], tooltip: { trigger: "item", formatter: "{b}<br/>{c}条 · {d}%" }, legend: { bottom: 0 }, series: [{ type: "pie", radius: [50, 82], center: ["50%", "43%"], itemStyle: { borderColor: "#fff", borderWidth: 2 }, data: [...counts].map(([name, value]) => ({ name, value })) }] };
  }, [topicPosts]);

  return (
    <>
      <div className="control-band"><div><strong>案例分析模式</strong><span>从代表用户或文化主题出发，组织可复核的证据链</span></div><div className="segmented"><button className={mode === "user" ? "active" : ""} onClick={() => setMode("user")}>用户案例</button><button className={mode === "topic" ? "active" : ""} onClick={() => setMode("topic")}>主题案例</button></div></div>
      {mode === "user" ? <div className="case-layout">
        <aside className="case-selector"><div className="case-selector-head"><span>代表用户</span><strong>{Math.min(caseUsers.length, 18)}</strong></div>{caseUsers.slice(0, 18).map((user) => <button className={selectedUser?.id === user.id ? "active" : ""} key={user.id} onClick={() => setSelectedUserId(user.id)}><span style={{ background: COLORS[user.cluster3 - 1] }}>{user.name.slice(0, 1)}</span><div><strong>{user.name}</strong><small>{user.cluster3Name}</small></div><ChevronRight size={14} /></button>)}</aside>
        <div className="case-main">
          <section className="case-hero"><div className="case-avatar" style={{ background: COLORS[selectedUser.cluster3 - 1] }}>{selectedUser.name.slice(0, 1)}</div><div><span>典型用户案例</span><h2>{selectedUser.name}</h2><p>{selectedUser.accountType} · {selectedUser.region} · {selectedUser.ip}</p></div><Badge tone={`cluster-${selectedUser.cluster3}`}>{selectedUser.cluster3Name}</Badge></section>
          <div className="case-metrics"><div><strong>{compactNumber(selectedUser.followers)}</strong><span>粉丝数</span></div><div><strong>{selectedUser.relatedPosts}</strong><span>相关微博</span></div><div><strong>{compactNumber(selectedUser.weightedInteractions)}</strong><span>加权互动</span></div><div><strong>{selectedUser.degree}</strong><span>核心网络邻居</span></div></div>
          <div className="two-column"><Panel title="文化主题参与" subtitle="该用户在高可信微博中的主题分布"><Chart option={userTopicOption} height={320} /></Panel><Panel title="一阶关系网络" subtitle={`${egoNodes.length}个节点 · ${egoEdges.length}条内部关系`}>{egoEdges.length ? <Chart option={egoOption} height={320} /> : <EmptyState>该用户在核心内部网络中没有可展示的关系。</EmptyState>}</Panel></div>
          <Panel title="代表微博" subtitle={`展示该用户现有的 ${userPosts.length} 条相关微博`}><div className="case-posts">{userPosts.slice(0, 8).map((post) => <article key={post.id}><div><strong>{post.date}</strong><span>{post.topics.join(" · ")}</span></div><p>{post.text}</p><div className="case-post-foot"><span>赞 {compactNumber(post.likes)} · 评 {compactNumber(post.comments)} · 转 {compactNumber(post.reposts)}</span><a href={post.url} target="_blank" rel="noreferrer"><ExternalLink size={14} /></a></div></article>)}</div></Panel>
        </div>
      </div> : <>
        <div className="topic-selector">{TOPICS.map((topic, index) => <button className={selectedTopic === topic ? "active" : ""} key={topic} onClick={() => setSelectedTopic(topic)}><span style={{ background: COLORS[index] }} /><strong>{topic}</strong><small>{formatNumber((analysis?.posts || data.allPosts).filter((post) => post.topics.includes(topic)).length)}条</small></button>)}</div>
        <div className="stats-grid compact"><Stat label="主题相关微博" value={formatNumber(topicPosts.length)} detail="当前研究子集" /><Stat label="涉及传播用户" value={formatNumber(new Set(topicPosts.map((post) => post.userId)).size)} detail="包含非核心候选用户" tone="coral" /><Stat label="累计互动" value={compactNumber(topicPosts.reduce((sum, post) => sum + (post.engagement || 0), 0))} detail="点赞、评论与转发合计" tone="gold" /><Stat label="时间跨度" value={topicYears.length ? `${topicYears[0][0]}—${topicYears.at(-1)[0]}` : "—"} detail="现有历史数据" tone="blue" /></div>
        <div className="two-column unequal"><Panel title={`${selectedTopic}年度变化`} subtitle="观察该主题在历史数据中的出现节奏"><Chart option={topicTrendOption} height={350} /></Panel><Panel title="传播群体构成" subtitle="按微博作者所属K=3群体统计"><Chart option={topicClusterOption} height={350} /></Panel></div>
        <div className="two-column"><Panel title="主要传播用户" subtitle="优先按相关微博数量，其次按内容互动量排序"><div className="topic-user-ranking">{topicUsers.map((user, index) => <div key={user.id}><span>{index + 1}</span><div><strong>{user.name}</strong><small>{user.clusterName}</small></div><b>{user.posts}条</b><em>{compactNumber(user.engagement)}互动</em></div>)}</div></Panel><Panel title="高互动代表内容" subtitle="当前主题与研究子集中的代表性微博"><div className="case-posts compact">{[...topicPosts].sort((a, b) => (b.engagement || 0) - (a.engagement || 0)).slice(0, 6).map((post) => <article key={post.id}><div><strong>{post.userName}</strong><span>{post.date}</span></div><p>{post.text}</p><div className="case-post-foot"><span>{compactNumber(post.engagement)}互动</span><a href={post.url} target="_blank" rel="noreferrer"><ExternalLink size={14} /></a></div></article>)}</div></Panel></div>
      </>}
    </>
  );
}

function MethodView() {
  const features = [
    ["用户属性视图", "14项建模特征", "账号类型、认证状态、地域、粉丝规模、关注数和微博量等。", Users],
    ["内容兴趣视图", "11项建模特征", "民族节庆、非遗技艺、民族饮食、文化景点、歌舞民俗的参与占比。", BarChart3],
    ["互动行为视图", "12项建模特征", "点赞、评论、转发、互动对象数、互动强度和相关活跃跨度等。", Activity],
    ["核心网络视图", "10项补充特征", "入度、出度、PageRank、连通分量、互惠关系和孤立状态等。", GitBranch],
  ];
  return (
    <>
      <Panel title="研究对象与问题" subtitle="系统回答的是传播参与模式，而不是用户民族身份">
        <div className="research-question">
          <div className="question-number">RQ</div>
          <div><h3>哪些类型的微博用户参与了海南民族文化旅游话题传播，他们的内容兴趣、互动行为和关系结构有何差异？</h3><p>{data.meta.studyDefinition}</p></div>
        </div>
      </Panel>
      <div className="method-grid">
        {features.map(([title, count, description, Icon], index) => <article className="method-card" key={title}><div className="method-icon" style={{ color: COLORS[index] }}><Icon size={22} /></div><span>{count}</span><h3>{title}</h3><p>{description}</p></article>)}
      </div>
      <div className="two-column">
        <Panel title="聚类流程" subtitle="所有过程均可由现有脚本和结构化表复现">
          <ol className="method-steps">
            <li><span>1</span><div><strong>字段清理</strong><p>删除ID、昵称、日期文本与高度重复的原始字段。</p></div></li>
            <li><span>2</span><div><strong>数值变换</strong><p>对长尾计数使用log1p，比例类特征保留原尺度。</p></div></li>
            <li><span>3</span><div><strong>视图标准化</strong><p>属性、内容、互动三个视图分别标准化并等权拼接。</p></div></li>
            <li><span>4</span><div><strong>KMeans比较</strong><p>在K=2至8之间比较轮廓系数、CH、DBI与稳定性。</p></div></li>
            <li><span>5</span><div><strong>结果解释</strong><p>结合群体中心、代表用户和关系网络形成画像。</p></div></li>
          </ol>
        </Panel>
        <Panel title="解释原则" subtitle="避免把可视化结果扩张为数据不能支持的结论">
          <div className="principle-list">
            <div><CheckCircle2 size={18} /><p><strong>可以说明</strong><span>用户在现有微博样本中的传播参与、内容偏好和互动模式差异。</span></p></div>
            <div><CheckCircle2 size={18} /><p><strong>可以比较</strong><span>不同群体的规模、账号构成、粉丝水平、互动强度和网络位置。</span></p></div>
            <div className="negative"><X size={18} /><p><strong>不能推断</strong><span>用户真实民族身份、现实社会关系或整个微博平台的总体分布。</span></p></div>
            <div className="negative"><X size={18} /><p><strong>不能夸大</strong><span>内部网络边较少，不能单独支撑完整的社区结构结论。</span></p></div>
          </div>
        </Panel>
      </div>
      <Panel title="系统当前定位" subtitle="项目制增强成果版本">
        <div className="deliverable-row">
          <div><Database size={21} /><p><strong>内容1：数据采集与存储</strong><span>复用历史采集结果，完成导入、去重、规则审计和结构化存储展示。</span></p></div>
          <ArrowRight size={18} />
          <div><Network size={21} /><p><strong>内容5：关系挖掘与群体聚类</strong><span>完成多视图分群、联动筛选、传播路径、关系网络与典型案例。</span></p></div>
          <ArrowRight size={18} />
          <div><FileText size={21} /><p><strong>成果：原型系统与实践报告</strong><span>形成可现场演示、可截图、可复核数据口径的基础成果。</span></p></div>
        </div>
      </Panel>
    </>
  );
}

function App() {
  const [active, setActive] = useState("overview");
  const [menuOpen, setMenuOpen] = useState(false);
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [title, subtitle] = PAGE_TITLES[active];
  const filterActive = Object.values(filters).some((value) => value !== "all");
  const filteredPosts = useMemo(() => data.allPosts.filter((post) => (
    (filters.year === "all" || post.year === Number(filters.year))
    && (filters.topic === "all" || post.topics.includes(filters.topic))
    && (filters.cluster === "all" || post.cluster === Number(filters.cluster))
    && (filters.region === "all" || post.region === filters.region)
  )), [filters]);
  const postUserIds = useMemo(() => new Set(filteredPosts.map((post) => post.userId)), [filteredPosts]);
  const contentScoped = filters.year !== "all" || filters.topic !== "all";
  const filteredUsers = useMemo(() => data.users.filter((user) => (
    (filters.cluster === "all" || user.cluster3 === Number(filters.cluster))
    && (filters.region === "all" || user.region === filters.region)
    && (!contentScoped || postUserIds.has(user.id))
  )), [filters.cluster, filters.region, contentScoped, postUserIds]);
  const analysis = useMemo(() => ({ filters, active: filterActive, posts: filteredPosts, users: filteredUsers }), [filters, filterActive, filteredPosts, filteredUsers]);
  const filteredPages = new Set(["overview", "content", "network", "users", "cases"]);

  const views = {
    overview: <Overview analysis={analysis} />, pipeline: <Pipeline />, audit: <AuditView />, content: <ContentView analysis={analysis} />, clusters: <ClusterView />, network: <NetworkView analysis={analysis} />, users: <UsersView analysis={analysis} />, cases: <CasesView analysis={analysis} />, method: <MethodView />,
  };

  const navigate = (id) => { setActive(id); setMenuOpen(false); window.scrollTo({ top: 0, behavior: "smooth" }); };

  return (
    <div className="app-shell">
      <div className="mobile-header"><button className="icon-button dark" onClick={() => setMenuOpen(true)} title="打开导航"><Menu size={20} /></button><strong>民族文化旅游分析</strong><span>项目原型</span></div>
      {menuOpen && <button className="sidebar-overlay" onClick={() => setMenuOpen(false)} aria-label="关闭导航" />}
      <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
        <div className="brand"><div className="brand-mark"><Network size={25} /></div><div><strong>海南民族文旅网络</strong><span>用户关系挖掘与群体聚类</span></div><button className="icon-button dark sidebar-close" onClick={() => setMenuOpen(false)} title="关闭导航"><X size={18} /></button></div>
        <div className="sidebar-section-label">分析模块</div>
        <nav>{NAV_ITEMS.map(({ id, label, icon: Icon }) => <button key={id} className={active === id ? "active" : ""} onClick={() => navigate(id)}><Icon size={18} /><span>{label}</span><ChevronRight className="nav-chevron" size={14} /></button>)}</nav>
        <div className="sidebar-foot"><span>数据快照</span><strong>{data.meta.dateRange.end}</strong><small>课题5 · 项目实践版</small></div>
      </aside>
      <main>
        <header className="page-header">
          <div className="page-title"><div className="page-kicker"><span>课题 5</span><b>微博民族文化传播研究</b></div><h1>{title}</h1><p>{subtitle}</p></div>
          <div className="header-status"><CircleDot size={15} /><div><span>数据已载入</span><strong>{data.meta.dateRange.end}</strong></div><div className="header-metric"><span>{filterActive ? "当前用户" : "核心用户"}</span><strong>{formatNumber(filterActive ? filteredUsers.length : data.stats.coreUsers)}</strong></div></div>
        </header>
        <div className="page-content">{filteredPages.has(active) && <GlobalFilterBar filters={filters} setFilters={setFilters} posts={filteredPosts} users={filteredUsers} />}{views[active]}</div>
        <footer><span>海南民族文旅社交网络分析系统</span><span>研究对象为话题传播参与者，不代表真实民族身份</span></footer>
      </main>
    </div>
  );
}

export default App;
