# Kịch bản thuyết trình 10 phút

Đề tài: Rủi ro, lợi suất, thanh khoản và chiến lược đầu tư trên TTCK Việt Nam (2015–2026) với PySpark  
Nhóm ___ · Đào Duy Bảo (33241026123, nhóm trưởng) · Mạnh Hồ Kiên (33241026046)

Tổng cộng 20 slide, khoảng 1425 từ (≈ 9–10 phút ở tốc độ ~130 từ/phút). Gợi ý phân vai: Bảo trình bày slide 1–9 (bài toán, dữ liệu, pipeline, Q1); Kiên trình bày slide 10–20 (Q2–Q5, dashboard, kết luận). Các con số đều lấy tự động từ output pipeline.

## Slide 1. Trang bìa  _(~38 giây · Bảo)_

Kính chào thầy/cô và các bạn. Nhóm em xin trình bày đề tài phân tích rủi ro, lợi suất, thanh khoản và chiến lược đầu tư trên thị trường chứng khoán Việt Nam giai đoạn 2015–2026. Toàn bộ số liệu là dữ liệu thật, gần 1.739.930 dòng giá ngày, được xử lý bằng một pipeline PySpark có thể chạy lại từ đầu. Bài trình bày khoảng 10 phút gồm: bài toán, dữ liệu, pipeline, năm câu hỏi phân tích, dashboard và khuyến nghị.

## Slide 2. Bài toán: nhà đầu tư nên phân bổ vốn thế nào trên thị trường Việt Nam?  _(~36 giây · Bảo)_

Thị trường Việt Nam tăng trưởng nhanh nhưng biến động mạnh, thanh khoản tập trung và có nhiều cú sốc như 2018, COVID-19 năm 2020 và thắt chặt tín dụng năm 2022. Câu hỏi cốt lõi: nên phân bổ vốn vào ngành nào, cổ phiếu nào, và các chiến lược định lượng phổ biến có thực sự hiệu quả sau chi phí hay không. Nhóm cụ thể hoá thành năm câu hỏi với KPI đo lường rõ ràng.

## Slide 3. Dữ liệu thật, công khai, đa nguồn: có thể kiểm chứng  _(~31 giây · Bảo)_

Dữ liệu được tải trực tiếp từ API công khai ngày 28/11/2026: giá OHLCV đã điều chỉnh từ DNSE, danh mục niêm yết và phân ngành ICB từ Vietcap, rổ VN30, và dữ liệu VNDirect dùng để đối chiếu chéo. Tổng cộng 1.739.930 bản ghi, 711 mã gồm 412 mã HOSE và 299 mã HNX, 2.971 phiên giao dịch, vượt xa ngưỡng 100 nghìn dòng của đề bài.

## Slide 4. Kiến trúc: Data → PySpark → Analytics → Dashboard / App  _(~35 giây · Bảo)_

Kiến trúc theo mô hình medallion. Tầng raw lưu JSON gốc; bronze là Parquet đọc bằng schema tường minh; silver là dữ liệu đã làm sạch, phân vùng theo năm, kèm đặc trưng window; gold là các bảng KPI, backtest và kết quả MLlib, xuất cả Parquet và CSV; cuối cùng là star schema cho Tableau, Power BI và ứng dụng Streamlit. Mọi đường dẫn cấu hình trong config.py, chạy toàn bộ bằng một lệnh run_pipeline.sh.

## Slide 5. Kiểm soát chất lượng dữ liệu bằng PySpark  _(~39 giây · Bảo)_

Bước làm sạch kiểm tra null, trùng khoá ticker–ngày (687 dòng bị loại), vi phạm quy tắc giá (1.642 dòng giá đóng cửa nằm ngoài biên cao–thấp), ngoại lai lợi suất vượt biên độ sàn (7.239 quan sát được winsorize), và tỉ lệ phiên thiếu 7,38%. Đối chiếu chéo với VNDirect cho sai số tuyệt đối trung bình 0,286%, 92,4% quan sát lệch dưới 0,5%. Nhóm đã chạy lại toàn bộ pipeline từ đầu trên thư mục trống và thu được kết quả trùng khớp.

## Slide 6. Kỹ thuật PySpark: join, window, Spark SQL, MLlib  _(~39 giây · Bảo)_

Pipeline sử dụng đủ các kỹ thuật đề bài yêu cầu: đọc với schema tường minh, explode mảng JSON, lọc, groupBy và agg, join ba bảng tham chiếu với broadcast join, xử lý thời gian theo múi giờ Việt Nam, window function cho lợi suất, đường trung bình, biến động 20 phiên, beta 250 phiên, xếp hạng và percent_rank theo tháng, Spark SQL với CTE và RANK, và MLlib cho phân loại và phân cụm. Kết quả ghi Parquet phân vùng theo năm và CSV.

## Slide 7. Thị trường 2015–2026: VN-Index tăng 3,0 lần nhưng sụt sâu -45,3%  _(~36 giây · Bảo)_

VN-Index tăng từ 544,45 điểm lên 1653,9 điểm, tương đương CAGR 9,8% mỗi năm, đạt đỉnh 1927,94 ngày 18/05/2026. Nhưng mức sụt giảm tối đa lên tới -45,3% vào ngày 24/03/2020. Thanh khoản bình quân tăng từ khoảng 788 tỷ đồng mỗi phiên năm 2015 lên 21.327 tỷ năm 2025. Lưu ý giá trị giao dịch tính từ giá điều chỉnh nên số liệu quá khứ bị đánh giá thấp, nhóm đã nêu trong phần hạn chế.

## Slide 8. Q1 · Ngân hàng và Bán lẻ dẫn đầu lợi suất điều chỉnh rủi ro  _(~27 giây · Bảo)_

Chỉ số ngành đồng tỉ trọng chỉ gồm cổ phiếu đủ thanh khoản. Ngân hàng có Sharpe 0,64, CAGR 17,7%; Bán lẻ Sharpe 0,59; Bảo hiểm 0,40. Ở chiều ngược lại, Y tế có Sharpe âm. Biểu đồ bong bóng cho thấy rủi ro cao không đồng nghĩa lợi suất cao, nhiều ngành biến động lớn nhưng CAGR thấp.

## Slide 9. Q1 · Luân chuyển ngành không bền vững: “ngành nóng” năm nay hiếm khi thắng năm sau  _(~29 giây · Bảo)_

Bản đồ nhiệt lợi suất năm cho thấy ngành dẫn đầu thay đổi gần như mỗi năm. Tương quan thứ hạng giữa năm t và t+1 trung bình chỉ 0,04, có 6 trên 11 cặp năm âm. Hàm ý: chiến lược đuổi theo ngành thắng năm trước không có cơ sở; nên phân bổ lõi theo ngành có Sharpe bền vững dài hạn.

## Slide 10. Q2 · Thanh khoản tập trung: top-10 mã chiếm 32,7% giá trị giao dịch  _(~28 giây · Kiên)_

Trung bình mỗi tháng, 10 mã lớn nhất chiếm 32,7% tổng giá trị giao dịch, dao động 21,8%, 45,0%; top-30 chiếm 60,3%. Cơ cấu cũng dịch chuyển: năm 2026 Ngân hàng chiếm 25,4% giá trị giao dịch so với 10,0% năm 2015. Với quỹ lớn, rủi ro thanh khoản giới hạn đáng kể tập cổ phiếu có thể đầu tư.

## Slide 11. Q2 · Có phần bù kém thanh khoản: nhưng chỉ ở trung bình, không ở trung vị  _(~33 giây · Kiên)_

Chia cổ phiếu thành 5 nhóm theo ADTV đầu tháng: nhóm kém thanh khoản nhất có lợi suất tháng kế tiếp trung bình 1,64%, cao hơn nhóm thanh khoản nhất 0,92%. Tuy nhiên trung vị đều xấp xỉ 0 và tỉ lệ tháng dương nhóm 1 chỉ 48,0%, nghĩa là phần bù đến từ vài cổ phiếu tăng đột biến, khó khai thác trong thực tế do chi phí và trượt giá.

## Slide 12. Q3 · Đa dạng hoá ngành suy yếu đúng lúc cần nhất: tương quan 0,52 → 0,75  _(~29 giây · Kiên)_

Tương quan trung bình giữa các cặp ngành ở giai đoạn bình thường là 0,52, nhưng tăng lên 0,61 năm 2018, 0,73 khi COVID-19 và 0,75 năm 2022. VN-Index giảm lần lượt -25,0%, -32,3% và -38,2% trong ba giai đoạn. Đa dạng hoá chỉ trong cổ phiếu nội địa là chưa đủ; cần thêm tiền mặt, trái phiếu hoặc tài sản khác.

## Slide 13. Q4 · Sau phí 0,3%/chiều, không chiến lược nào thắng VN-Index: nhưng Low-Vol giảm rủi ro  _(~28 giây · Kiên)_

Backtest hằng tháng từ 2016-02 đến 2026-11, cổ phiếu đủ thanh khoản, chi phí 0,3% mỗi chiều. Momentum có tính đơn điệu yếu: nhóm thắng Q5 đạt CAGR 6,6% so với nhóm thua Q1 1,5%, nhưng vẫn thua VN-Index 10,8%. Low-volatility có CAGR 5,4% nhưng max drawdown chỉ -38,4% và beta 0,61, phù hợp nhà đầu tư ưu tiên phòng thủ.

## Slide 14. Q5 · MLlib: AUC ≈ 0,54: yếu nhưng có giá trị kinh tế  _(~42 giây · Kiên)_

Bài toán: dự báo cổ phiếu có lợi suất tháng sau cao hơn trung vị toàn thị trường. Đặc trưng là percent_rank theo tháng của động lượng, biến động, RSI, thanh khoản, cùng biến thị trường. Chia theo thời gian: huấn luyện đến 12/2022, kiểm tra từ 2023. GBT và Random Forest đạt AUC kiểm tra 0,543, chỉ nhỉnh hơn ngẫu nhiên 0,5, đúng với thị trường gần hiệu quả. Nhưng nhóm 20% xác suất cao nhất tích luỹ 56,6% so với -21,4% của nhóm thấp nhất và 48,8% của VN-Index.

## Slide 15. Q5 · K-Means phát hiện 4 chế độ thị trường: tháng 11/2026: “Suy giảm / hoảng loạn”  _(~41 giây · Kiên)_

K-Means với k=4 trên các đặc trưng thị trường hằng tháng: động lượng, biến động, độ rộng, tỉ lệ mã trên MA200, drawdown và thay đổi thanh khoản. Bốn chế độ được đặt tên theo quy tắc: Đi ngang / tích luỹ (68 tháng), Tăng trưởng / bùng nổ thanh khoản (29 tháng), Suy giảm / hoảng loạn (26 tháng), Hồi phục từ đáy (19 tháng). Tháng gần nhất được xếp vào chế độ “Suy giảm / hoảng loạn”, tín hiệu nên thận trọng về tỉ trọng cổ phiếu.

## Slide 16. Power BI và Tableau dùng chung một star schema  _(~36 giây · Kiên)_

Phần trực quan hoá dùng chung một star schema xuất từ pipeline, nên số trên dashboard khớp với báo cáo. Bên trái là trang tổng quan của báo cáo Power BI: thẻ KPI, VN-Index so với MA200, thanh khoản theo năm và cơ cấu ngành; bộ lọc năm tác động lên mọi visual. Tệp pbix có ba trang, khoảng 37 measure DAX và theme riêng. Tableau có ba dashboard tương tự trong tệp twbx đóng gói kèm dữ liệu.

## Slide 17. Ứng dụng Streamlit 8 trang: tra cứu tương tác toàn bộ kết quả  _(~35 giây · Kiên)_

Ứng dụng Streamlit có 8 trang: tổng quan, thị trường và thanh khoản, hiệu quả ngành, tra cứu cổ phiếu có bộ lọc sàn, ngành, thanh khoản và VN30, tương quan và khủng hoảng, backtest, học máy và chế độ thị trường, và trang pipeline với báo cáo chất lượng dữ liệu. Ứng dụng đọc trực tiếp output gold, có cache, và có thể triển khai lên Streamlit Community Cloud bằng bộ dữ liệu mẫu.

## Slide 18. Tổng hợp insight & khuyến nghị đầu tư  _(~23 giây · Kiên)_

Tóm lại năm phát hiện chính và khuyến nghị tương ứng như trên bảng. Điểm xuyên suốt: thị trường Việt Nam thưởng cho sự kiên nhẫn và kỷ luật quản trị rủi ro hơn là việc đuổi theo ngành nóng hay các chiến lược giao dịch tần suất cao.

## Slide 19. Hạn chế, hướng phát triển & khả năng tái lập  _(~36 giây · Kiên)_

Hạn chế chính: thiên lệch sống sót do API không trả dữ liệu mã đã huỷ niêm yết; giá trị giao dịch tính từ giá điều chỉnh; chưa có dữ liệu cơ bản như báo cáo tài chính. Hướng phát triển: bổ sung dữ liệu cơ bản và vĩ mô, streaming dữ liệu realtime, triển khai trên cụm Spark. Về tái lập: một lệnh run_pipeline.sh chạy lại toàn bộ, README hướng dẫn chi tiết, kèm dữ liệu mẫu.

## Slide 20. Cảm ơn & hỏi đáp  _(~16 giây · Kiên)_

Phần trình bày của nhóm em đến đây là kết thúc. Nhóm em xin cảm ơn thầy cô và các bạn đã lắng nghe, và rất mong nhận được câu hỏi cũng như góp ý.
