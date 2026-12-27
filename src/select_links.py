"""Chon link de cao: uu tien van ban lien quan doanh nghiep, cap trung uong."""
import pandas as pd

from crawl_vbpl_list import OUT, is_relevant

# Bổ sung nhóm ngành nghề mà bộ lọc ban đầu còn thiếu
EXTRA = """tai-chinh phi hoa-don tien-luong viec-lam cong-thuong cong-nghiep
nong-nghiep thuy-san thuc-pham duoc y-te giao-duc van-tai giao-thong du-lich
dien-luc nang-luong khoang-san hoa-chat quy-chuan tieu-chuan chat-luong
cong-nghe vien-thong quang-cao tin-dung""".split()

d = pd.read_csv(OUT / "links.csv", dtype=str)
slug = d.url.str.split("/chi-tiet/").str[-1].str.rsplit("--", n=1).str[0]
core = d.url.map(is_relevant)
extra = slug.map(lambda s: any(f"-{k}-" in f"-{s}-" for k in EXTRA))
d["group"] = 2
d.loc[extra, "group"] = 1
d.loc[core, "group"] = 0
d["local"] = slug.str.contains(r"-(?:ubnd|hdnd)(?:-|$)")
pick = d.sort_values(["group", "local"], kind="stable").head(15000)
print("Tổng link đọc được:", len(d))
print("Số link được chọn theo nhóm:")
print(pick.groupby(["group", "local"]).size())
d.to_csv(OUT / "links_all.csv", index=False)
pick[["doc_id", "url", "lastmod"]].to_csv(OUT / "links.csv", index=False)