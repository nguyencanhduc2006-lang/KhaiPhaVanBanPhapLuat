from datasets import load_dataset
import pandas as pd

# 1. Tải thông tin văn bản
metadata = load_dataset(
    "th1nhng0/vietnamese-legal-documents",
    "metadata",
    split="data"
)

df = metadata.to_pandas()

# 2. Tải dữ liệu quan hệ
relationships = load_dataset(
    "th1nhng0/vietnamese-legal-documents",
    "relationships",
    split="data"
)

df_rel = relationships.to_pandas()

# 3. Lưu dữ liệu
df.to_parquet("metadata.parquet", index=False)
df_rel.to_parquet("relationships.parquet", index=False)

# 4. Kiểm tra
print("Số văn bản:", len(df))
print("Số quan hệ:", len(df_rel))

print(df.head())