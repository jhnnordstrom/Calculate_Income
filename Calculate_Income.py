import sys
import pandas as pd
import yfinance as yf
from rich.console import Console
from rich.table import Table

console = Console()

def get_live_usd_cad_rate():
    try:
        ticker = yf.Ticker("USDCAD=X")
        rate = float(ticker.fast_info["last_price"])
        console.print(
            f"[green]✅ Live USD/CAD rate:[/green] "
            f"[bold cyan]1 USD = {rate:.4f} CAD[/bold cyan]\n"
        )
        return rate
    except Exception as e:
        console.print(f"[red]❌ Could not fetch live rate ({e}). Using fallback 1.40780.[/red]\n")
        return 1.40780

if len(sys.argv) < 2:
    console.print("[yellow]Usage: python3 Calculate_Income.py <csv_file>[/yellow]")
    sys.exit(1)

csv_file_path = sys.argv[1]
console.print(f"[dim]📂 Reading:[/dim] [bold]{csv_file_path}[/bold]\n")

USD_CAD_RATE = get_live_usd_cad_rate()

# --- Stock Dividnd intentionally excluded ---
ops = ["Dividend", "Distribution", "Interest"]
label_map = {
    "Dividend": "Dividends",
    "Distribution": "Distributions",
    "Interest": "Interest",
}

try:
    df = pd.read_csv(csv_file_path, sep=";", quotechar='"', dtype=str)
except FileNotFoundError:
    console.print(f"[red]❌ File not found: {csv_file_path}[/red]")
    sys.exit(1)

df["Net amount"] = pd.to_numeric(
    df["Net amount"].astype(str).str.replace(",", "", regex=False),
    errors="coerce",
).fillna(0)

df["Currency"] = df["Account description"].str.startswith("USD").map({True: "USD", False: "CAD"})
df["CAD amount"] = df["Net amount"] * df["Currency"].map({"USD": USD_CAD_RATE, "CAD": 1.0})

summary = (
    df[df["Operation"].isin(ops)]
    .groupby(["Account description", "Operation"], as_index=False)["CAD amount"]
    .sum()
)

pivot = (
    summary.pivot(index="Operation", columns="Account description", values="CAD amount")
    .reindex(ops)
    .fillna(0)
)

# --- helpers ---
def fmt_money(v):
    """Accounting style: negatives in parentheses, thousands separated."""
    return f"({abs(v):,.2f})" if v < 0 else f"{v:,.2f}"

def color_for(v):
    if v < 0:
        return "red"
    if v > 0:
        return "green"
    return "bright_black"

grand = {op: 0.0 for op in ops}
grand_total = 0.0

margin_grand = {op: 0.0 for op in ops}   # NEW
margin_total = 0.0                       # NEW

# --- per-account tables ---
for acct in df["Account description"].dropna().unique():
    col = pivot[acct] if acct in pivot.columns else pd.Series(0.0, index=ops)
    native = "USD" if acct.startswith("USD") else "CAD"
    subtitle = (
        native if native == "CAD"
        else f"{native} · converted at {USD_CAD_RATE:.4f}"
    )

    table = Table(
        title=f"📊  [bold]{acct}[/bold]   [dim]({subtitle})[/dim]",
        title_justify="left",
        header_style="bold white on dark_blue",
        border_style="bright_blue",
        row_styles=["", "on grey11"],
        expand=False,
    )
    table.add_column("Income Type", style="bold", min_width=16)
    table.add_column("Total (CAD)", justify="right", min_width=14)

    is_margin = "margin" in acct.lower()   # NEW

    acct_total = 0.0
    for op in ops:
        v = float(col[op])
        acct_total += v
        grand[op] += v
        if is_margin:                       # NEW
            margin_grand[op] += v
        table.add_row(label_map[op], f"[{color_for(v)}]{fmt_money(v)}[/{color_for(v)}]")
    grand_total += acct_total
    if is_margin:                           # NEW
        margin_total += acct_total

    table.add_section()
    total_color = "red" if acct_total < 0 else "bold green"
    table.add_row("[bold]TOTAL[/bold]", f"[{total_color}]{fmt_money(acct_total)}[/{total_color}]")

    console.print(table)
    console.print()

# --- NEW: margin-only combined table ---
mtable = Table(
    title="📊  [bold]GRAND TOTAL - All Margin Accounts[/bold]   [dim](CAD + USD Margin, USD converted)[/dim]",
    title_justify="left",
    header_style="bold white on dark_magenta",
    border_style="bright_magenta",
    row_styles=["", "on grey11"],
    expand=False,
)
mtable.add_column("Income Type", style="bold", min_width=16)
mtable.add_column("Total (CAD)", justify="right", min_width=14)

for op in ops:
    v = margin_grand[op]
    mtable.add_row(label_map[op], f"[{color_for(v)}]{fmt_money(v)}[/{color_for(v)}]")

mtable.add_section()
m_total_color = "red" if margin_total < 0 else "bold green"
mtable.add_row("[bold]TOTAL[/bold]", f"[{m_total_color}]{fmt_money(margin_total)}[/{m_total_color}]")
console.print(mtable)
console.print()

# --- grand total table ---
gtable = Table(
    title="📈  [bold]GRAND TOTAL — All Accounts[/bold]",
    title_justify="left",
    header_style="bold white on dark_green",
    border_style="bright_green",
    row_styles=["", "on grey11"],
)
gtable.add_column("Income Type", style="bold", min_width=16)
gtable.add_column("Total (CAD)", justify="right", min_width=14)

for op in ops:
    v = grand[op]
    gtable.add_row(label_map[op], f"[{color_for(v)}]{fmt_money(v)}[/{color_for(v)}]")

gtable.add_section()
total_color = "red" if grand_total < 0 else "bold green"
gtable.add_row("[bold]TOTAL[/bold]", f"[{total_color}]{fmt_money(grand_total)}[/{total_color}]")
console.print(gtable)
