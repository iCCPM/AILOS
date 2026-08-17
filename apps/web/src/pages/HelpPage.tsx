import { Link } from "react-router-dom";

const pages = [
  {
    to: "/",
    name: "今日",
    body: "查看系统给出的「下一步」，点「开始这一步」；想先澄清或放松时点「先聊聊」。今日任务进度只表示安排推进，不是掌握证明。",
  },
  {
    to: "/map",
    name: "知识地图",
    body: "从左到右逐层钻取（领域→主题→课时→技能单元）。绿阶表示已验证的掌握层级；不用红色表示「不会」。",
  },
  {
    to: "/mistakes",
    name: "错题本",
    body: "错题要走诊断→变式→再评闭环；未再评不能算解决。可拍照录入（需后端；不可用时先落本机草稿）。",
  },
  {
    to: "/school",
    name: "学校",
    body: "校历、考试日程与作业拍照。有作业或临近考试时，学校事项优先于系统自拟任务。",
  },
  {
    to: "/twin",
    name: "画像",
    body: "目标画像（覆盖式点亮，不展示分数缺口）、当前约束、缓冲与情绪。焦虑偏高时卡片会弱化强调。",
  },
  {
    to: "/companion",
    name: "陪伴",
    body: "温和对话，可请求讲解或出题。AI 只提议与解释，不会直接改写掌握等核心状态。",
  },
  {
    to: "/crawl",
    name: "采集",
    body: "运维向：站点源、粘贴入库、调度与智能抽取。发现候选须确认后才进入注册表。",
  },
  {
    to: "/settings",
    name: "设置",
    body: "大模型档案、AI 路由、采集策略、学生档案与规划策略。保存/测试反馈会出现在操作控件旁。",
  },
] as const;

export function HelpPage() {
  return (
    <section className="page">
      <h1>使用说明</h1>
      <p className="lead">
        Redmancy 会根据证据给出此刻最值得做的下一步，并推动错题闭环。没有积分、徽章或签到。
      </p>

      <div className="panel soft">
        <h3>建议怎么走</h3>
        <ol className="guide-steps">
          <li>
            打开 <Link to="/">今日</Link>，先看「下一步」。
          </li>
          <li>
            有作业或考试时，先去 <Link to="/school">学校</Link>。
          </li>
          <li>
            做错的题进入 <Link to="/mistakes">错题本</Link>，跟到再评通过。
          </li>
          <li>
            需要讲解或放松时，用 <Link to="/companion">陪伴</Link>。
          </li>
          <li>
            想看目标覆盖与当前约束，打开 <Link to="/twin">画像</Link> 或{" "}
            <Link to="/map">知识地图</Link>。
          </li>
        </ol>
      </div>

      <div className="panel soft">
        <h3>各页面</h3>
        <ul className="guide-page-list">
          {pages.map((item) => (
            <li key={item.to}>
              <Link className="guide-page-link" to={item.to}>
                {item.name}
              </Link>
              <p className="muted">{item.body}</p>
            </li>
          ))}
        </ul>
      </div>

      <div className="panel soft">
        <h3>本地启动（开发）</h3>
        <p className="muted">
          先启动 API（默认 <code>http://127.0.0.1:8000</code>），再运行{" "}
          <code>npm run dev:web</code>（默认 <code>http://127.0.0.1:5173</code>
          ）。后端不可达时多数页面会用本地草稿；完整说明见仓库{" "}
          <code>docs/USER_GUIDE.md</code>。
        </p>
      </div>

      <p className="guide-back">
        <Link className="btn ghost" to="/">
          返回今日
        </Link>
      </p>
    </section>
  );
}
