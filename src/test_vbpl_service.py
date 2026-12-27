from pathlib import Path
import json

import requests
from zeep import Client, Settings
from zeep.transports import Transport
from zeep.helpers import serialize_object


# Đường dẫn gốc Project
ROOT = Path(__file__).resolve().parents[1]

# Thư mục lưu kết quả kiểm tra
OUTPUT_DIR = (
    ROOT
    / "Data"
    / "raw"
    / "vbpl_crawl"
    / "inspect"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Web Service được công bố trên tên miền VBPL
WSDL_URL = (
    "https://ws.vbpl.vn/vbqppl.asmx?WSDL"
)


def test_service():

    session = requests.Session()

    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 "
            "LegalDataResearch/1.0"
        )
    })

    transport = Transport(
        session=session,
        timeout=40
    )

    settings = Settings(
        strict=False,
        xml_huge_tree=True
    )

    print("Đang kết nối Web Service VBPL...")

    try:

        client = Client(
            wsdl=WSDL_URL,
            transport=transport,
            settings=settings
        )

        print("\nKẾT NỐI WSDL THÀNH CÔNG")

        # Liệt kê các phương thức được công bố
        operations = list(
            client.service._binding._operations.keys()
        )

        print("\nCác phương thức:")
        for op in operations:
            print("-", op)

        # In cấu trúc phương thức tìm kiếm
        print("\nCẤU TRÚC TIMKIEMVANBANNEW:")
        print(client.service.TimKiemVanBanNew.__doc__)

        # Thực hiện một truy vấn nhỏ
        print("\nĐang thử tìm kiếm văn bản...")

        result = client.service.TimKiemVanBanNew(
            Keyword="doanh nghiệp",
            CoQuanBanHanh=None,
            LinhVucPhapLuat=None,
            SearchDenNgay=None,
            SearchTuNgay=None,
            TrangThaiBienTap=None,
            rowPerPage=5,
            currentPage=1,
            FieldSort="",
            Ascending=False
        )

        data = serialize_object(
            result,
            target_cls=dict
        )

        # Lưu phản hồi thực tế
        output_file = (
            OUTPUT_DIR / "soap_test_result.json"
        )

        with open(
            output_file,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                data,
                f,
                ensure_ascii=False,
                indent=4,
                default=str
            )

        print("\nTRUY VẤN THÀNH CÔNG")

        print("Các trường dữ liệu trả về:")

        for key in data.keys():
            print("-", key)

        print("\nTỔNG KẾT QUẢ:")

        print(data.get("TotalRecord"))

        print("\nĐã lưu dữ liệu tại:")
        print(output_file)

    except Exception as error:

        print("\nKHÔNG THỂ HOÀN THÀNH TRUY VẤN")

        print("Lỗi:", str(error))

        error_file = (
            OUTPUT_DIR / "soap_error.txt"
        )

        error_file.write_text(
            str(error),
            encoding="utf-8"
        )

        print("Đã lưu thông tin lỗi.")


if __name__ == "__main__":
    test_service()