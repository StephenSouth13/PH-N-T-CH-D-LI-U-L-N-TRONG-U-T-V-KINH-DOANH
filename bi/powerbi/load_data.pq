// Power Query (M) – tải star schema từ data/bi với THAM SỐ đường dẫn (tái lập trên máy khác chỉ cần đổi DataFolder)
// B1: Home > Manage Parameters > New: Name = DataFolder, Type = Text, Value = D:\...\project\data\bi\
// B2: Mỗi bảng: New Source > Blank Query > Advanced Editor > dán hàm dưới đây, đổi tên file.
let
    LoadCsv = (file as text) as table =>
        let
            Source = Csv.Document(File.Contents(DataFolder & file), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
            Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
            // đổi kiểu theo tên cột: date -> Date, chuỗi giữ nguyên, còn lại -> số thập phân (culture en-US để dấu chấm thập phân)
            Typed = Table.TransformColumnTypes(Promoted,
                List.Transform(Table.ColumnNames(Promoted), each
                    if List.Contains({"date", "month_date", "period_date", "first_date", "last_date", "start_date"}, _) then {_, type date}
                    else if List.Contains({"ticker", "short_name", "company_name", "exchange", "icb_code2", "sector_vi", "sector_en",
                                           "ym", "period", "strategy", "regime", "sector_a", "sector_b", "is_vn30", "liquid"}, _) then {_, type text}
                    else {_, type number}), "en-US")
        in
            Typed
in
    LoadCsv("fact_ticker_month.csv")
