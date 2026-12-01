"""소리 도둑 저장소의 Git 개발 통계 HTML을 생성합니다."""

from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(
        ["git", "-C", str(ROOT), *args], encoding="utf-8"
    ).strip()


def daily_counts():
    commits = Counter(date.fromisoformat(day) for day in git("log", "--format=%as", "HEAD").splitlines())
    start, end = min(commits), max(commits)
    days = (start + timedelta(days=offset) for offset in range((end - start).days + 1))
    return [(day, commits[day]) for day in days]


def draw_chart(days):
    left, top, width, height = 44, 30, 904, 220
    bottom = top + height
    slot = width / len(days)
    peak = max(count for _, count in days)
    tick = max(1, (peak + 3) // 4)
    limit = ((peak + tick - 1) // tick) * tick
    elements = [
        '<svg viewBox="0 0 968 302" role="img" aria-labelledby="chart-title">',
        '<title id="chart-title">일별 커밋 수</title>',
    ]
    for value in range(0, limit + 1, tick):
        y = bottom - height * value / limit
        elements.append(
            f'<path d="M{left} {y:g}h{width}" class="grid"/>'
            f'<text x="34" y="{y + 5:g}" text-anchor="end">{value}</text>'
        )
    label_interval = max(1, (len(days) - 1 + 6) // 7)
    for index, (day, count) in enumerate(days):
        center = left + (index + 0.5) * slot
        size = height * count / limit
        if count:
            elements.append(
                f'<rect x="{center - slot * .32:g}" y="{bottom - size:g}" '
                f'width="{slot * .64:g}" height="{size:g}" rx="2">'
                f'<title>{day.isoformat()} / {count}회</title></rect>'
            )
            elements.append(f'<text x="{center:g}" y="{bottom - size - 7:g}" text-anchor="middle">{count}</text>')
        if index % label_interval == 0 or index == len(days) - 1:
            if 0 < len(days) - 1 - index < label_interval / 2:
                continue
            label_x = min(max(center, 58), 930)
            elements.append(f'<text x="{label_x:g}" y="273" text-anchor="middle">{day:%m.%d}</text>')
    elements.append("</svg>")
    return "\n".join(elements)


def make_report(days, branch, head):
    start, end = days[0][0], days[-1][0]
    total = sum(count for _, count in days)
    rows = "\n".join(f'<tr><th scope="row">{day.isoformat()}</th><td>{count}</td></tr>' for day, count in days)
    return f"""<!DOCTYPE html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>소리 도둑 Git 개발 활동 보고서</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #101a28; color: #f6f3e9; font: 17px/1.6 "Malgun Gothic", system-ui, sans-serif; }}
  main {{ max-width: 1090px; margin: auto; padding: 48px 28px 66px; }}
  h1, h2, p, dl, dd {{ margin: 0; }}
  h1 {{ font-size: clamp(28px, 5vw, 42px); }}
  h2 {{ font-size: 22px; }}
  .eyebrow, dt {{ color: #acd1cb; }}
  .summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); margin: 30px 0; border-block: 1px solid #405366; }}
  .summary div {{ padding: 16px 14px; }}
  dd {{ font-size: clamp(23px, 3.2vw, 32px); font-weight: bold; }}
  .chart {{ background: #182739; padding: 22px 18px 0; border-radius: 8px; }}
  svg {{ display: block; width: 100%; }}
  svg text {{ font-size: 14px; fill: #e7ede9; }}
  svg rect {{ fill: #81d2c2; }}
  svg rect:hover {{ fill: #f3c57d; }}
  .grid {{ fill: none; stroke: #405366; }}
  .source {{ color: #afbec9; margin: 20px 0; font-size: 15px; }}
  summary {{ cursor: pointer; color: #acd1cb; }}
  table {{ margin-top: 12px; border-collapse: collapse; min-width: 230px; }}
  td, th {{ border-bottom: 1px solid #405366; padding: 3px 12px; text-align: left; }}
  td {{ text-align: right; }}
</style>
<main>
  <header><p class="eyebrow">소리 도둑</p><h1>Git 개발 활동 보고서</h1></header>
  <dl class="summary">
    <div><dt>개발 시작일</dt><dd>{start.isoformat()}</dd></div>
    <div><dt>마지막 커밋일</dt><dd>{end.isoformat()}</dd></div>
    <div><dt>개발 기간</dt><dd>{len(days)}일</dd></div>
    <div><dt>총 커밋</dt><dd>{total}회</dd></div>
  </dl>
  <section class="chart"><h2>일별 커밋 수</h2>{draw_chart(days)}</section>
  <p class="source">{escape(branch)}의 {escape(head)}까지 도달 가능한 커밋을 작성일로 집계했습니다. 개발 기간에는 시작일과 마지막 커밋일을 모두 포함했습니다.</p>
  <details>
    <summary>일별 데이터 보기</summary>
    <table><thead><tr><th scope="col">작성일</th><th scope="col">커밋 수</th></tr></thead>
    <tbody>{rows}</tbody></table>
  </details>
</main>
</html>
"""


if __name__ == "__main__":
    path = ROOT / "git-audit-report.html"
    path.write_text(
        make_report(daily_counts(), git("rev-parse", "--abbrev-ref", "HEAD"),
                    git("rev-parse", "--short", "HEAD")),
        encoding="utf-8",
    )
    print(path.name)
