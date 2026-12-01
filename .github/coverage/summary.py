"""JaCoCo CSV와 JUnit 결과를 읽어 GitHub Actions 요약(Markdown)을 출력합니다."""
import csv
import glob
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

CSV_PATH = "build/reports/jacoco/test/jacocoTestReport.csv"
AUTHOR = os.environ.get("COVERAGE_AUTHOR", "Hyiyek")


def pct(covered, missed):
    total = covered + missed
    return f"{covered / total * 100:.1f}%" if total else "-"


def load_rows():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sums(rows):
    keys = ["LINE_COVERED", "LINE_MISSED", "BRANCH_COVERED", "BRANCH_MISSED"]
    return {k: sum(int(r[k]) for r in rows) for k in keys}


def authored_classes():
    """AUTHOR가 처음 추가한 src/main 클래스 목록 (package, class)."""
    out = subprocess.run(
        ["git", "log", f"--author={AUTHOR}", "--diff-filter=A", "--name-only",
         "--format=", "--", "src/main/java"],
        capture_output=True, text=True, check=False,
    ).stdout.split()
    result = set()
    for path in out:
        if not path.endswith(".java") or not os.path.exists(path):
            continue
        rel = path[len("src/main/java/"):-len(".java")]
        pkg, _, cls = rel.rpartition("/")
        result.add((pkg.replace("/", "."), cls))
    return result


def test_counts():
    tests = failures = skipped = 0
    for path in glob.glob("build/test-results/test/*.xml"):
        root = ET.parse(path).getroot()
        tests += int(root.get("tests", 0))
        failures += int(root.get("failures", 0)) + int(root.get("errors", 0))
        skipped += int(root.get("skipped", 0))
    return tests, failures, skipped


def row(label, rows):
    s = sums(rows)
    return (f"| {label} | {pct(s['LINE_COVERED'], s['LINE_MISSED'])} | "
            f"{pct(s['BRANCH_COVERED'], s['BRANCH_MISSED'])} | {len(rows)} |")


def main():
    if not os.path.exists(CSV_PATH):
        print("## 테스트 커버리지\n\nJaCoCo 리포트가 생성되지 않았습니다.")
        return 1

    rows = load_rows()
    mine = authored_classes()
    my_rows = [r for r in rows if (r["PACKAGE"], r["CLASS"].split(".")[0]) in mine]

    def area(prefix):
        return [r for r in my_rows if r["PACKAGE"] == prefix or r["PACKAGE"].startswith(prefix + ".")]

    tests, failures, skipped = test_counts()
    lines = [
        "## 테스트 커버리지 (JaCoCo)",
        "",
        f"- 테스트: {tests}개 실행, 실패 {failures}개, 건너뜀 {skipped}개",
        "- 측정 제외: QueryDSL 생성 클래스(Q*), Application 진입점",
        "",
        "| 범위 | 라인 | 브랜치 | 클래스 수 |",
        "| --- | --- | --- | --- |",
        row("프로젝트 전체", rows),
        row(f"{AUTHOR} 작성 클래스 전체", my_rows),
        row("└ product", area("com.dropit.product")),
        row("└ drop.cache", area("com.dropit.drop.cache")),
        row("└ notification.email", area("com.dropit.notification.email")),
        "",
        f"<details><summary>{AUTHOR} 작성 클래스별 라인 커버리지</summary>",
        "",
        "| 클래스 | 라인 | 브랜치 |",
        "| --- | --- | --- |",
    ]
    for r in sorted(my_rows, key=lambda r: (r["PACKAGE"], r["CLASS"])):
        lines.append(
            f"| {r['PACKAGE'].replace('com.dropit.', '')}.{r['CLASS']} | "
            f"{pct(int(r['LINE_COVERED']), int(r['LINE_MISSED']))} | "
            f"{pct(int(r['BRANCH_COVERED']), int(r['BRANCH_MISSED']))} |"
        )
    lines += ["", "</details>"]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
