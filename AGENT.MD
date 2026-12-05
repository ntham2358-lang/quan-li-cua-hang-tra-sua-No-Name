AGENTS.md — Quy chuẩn giao diện, cấu trúc dự án và đặt tên
1. Mục tiêu
Tài liệu này quy định cách AI Agent và các thành viên xây dựng giao diện website quản lý trà sữa No Name.

Mục tiêu:
- Giao diện nhất quán giữa các màn hình và 5 vai trò người dùng.
- Cấu trúc source code rõ ràng, dễ tìm và dễ tích hợp.
- Tên file, thư mục, biến, hàm và component thống nhất.
- Không làm thay đổi kiến trúc hoặc công nghệ hiện có của dự án.
Ưu tiên số 1: Nếu repository đã có framework, cấu trúc thư mục hoặc convention đặt tên, hãy tiếp tục tuân thủ convention hiện tại. Các quy tắc dưới đây là chuẩn đề xuất khi dự án chưa có quy ước tương ứng; không tự ý đổi toàn bộ code cũ chỉ để khớp tài liệu này.
cấu truc mvc
VIEW – Frontend

Giao diện: HTML, CSS, JavaScript, hiển thị dữ liệu và nhận thao tác người dùng

Gửi yêu cầu / nhận kết quả

CONTROLLER – Backend

Tiếp nhận yêu cầu, xử lý nghiệp vụ, kiểm tra đăng nhập và phân quyền, gọi Model


MODEL – Backend

Xử lý dữ liệu, truy vấn và cập nhật cơ sở dữ liệu, định nghĩa các đối tượng nghiệp vụ
2. Định hướng thiết kế giao diện
2.1. Phong cách chung
Website cần có phong cách:
- Hiện đại, thân thiện, sạch sẽ và phù hợp thương hiệu cửa hàng trà sữa.
- Ưu tiên thao tác nhanh, dễ hiểu, hạn chế các bước không cần thiết.
- Giao diện quản lý rõ ràng, dữ liệu dễ đọc.
- Màn hình Order, Cashier và Bartender phải phù hợp thao tác tại quầy trên máy tính bảng hoặc màn hình POS.
- Các màn hình phải đồng nhất về màu sắc, font chữ, khoảng cách, nút bấm, bảng và biểu mẫu.
Không tự ý tạo một phong cách thiết kế khác nhau cho từng module.
2.2. Màu sắc đề xuất
Dùng màu qua CSS variables/design tokens, không rải mã màu trực tiếp khắp các file.
:root {
  --color-primary: #2f6b4f;
  --color-primary-hover: #24543d;
  --color-secondary: #e8f1eb;

  --color-background: #f7f8f6;
  --color-surface: #ffffff;
  --color-text: #202923;
  --color-text-muted: #68736c;

  --color-border: #e1e7e2;
  --color-success: #278451;
  --color-warning: #d99a25;
  --color-danger: #c94444;
  --color-info: #3478b8;

  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;

  --shadow-card: 0 2px 10px rgba(25, 45, 32, 0.06);
}
Đây là bảng màu khởi đầu. Nếu dự án đã có bộ nhận diện hoặc theme thì dùng bộ hiện có.
2.3. Bố cục trang quản trị
Các trang quản trị nên dùng chung bố cục:
+------------------------------------------------------+
| Header: Logo / Tên cửa hàng / Thông báo / Tài khoản  |
+-------------+----------------------------------------+
|             | Breadcrumb                             |
| Sidebar     | Tiêu đề trang              Nút hành động|
|             +----------------------------------------+
| Dashboard  | Bộ lọc / Tìm kiếm                       |
| Đơn hàng   +----------------------------------------+
| Menu       | Nội dung chính: bảng / biểu mẫu / thẻ    |
| Kho        |                                          |
| Nhân viên  |                                          |
| Báo cáo    |                                          |
+-------------+----------------------------------------+
Quy tắc:
- Header hiển thị thương hiệu, tài khoản đang đăng nhập và thao tác tài khoản.
- Sidebar chỉ hiển thị mục menu mà role được phép truy cập.
- Nội dung chính có tiêu đề rõ ràng và hành động chính dễ tìm.
- Breadcrumb được dùng ở trang có nhiều cấp điều hướng.
- Bảng dữ liệu cần có trạng thái loading, empty và error.
- Form cần có nhãn trường, thông báo lỗi và trạng thái gửi dữ liệu.
- Dùng modal/dialog để xác nhận hành động quan trọng như hủy đơn hoặc xóa dữ liệu.
- Không dùng màu sắc làm tín hiệu duy nhất; trạng thái cần có cả chữ hoặc biểu tượng.
2.4. Bố cục theo vai trò
Owner — Chủ cửa hàng
- Trang tổng quan tập trung vào số liệu và tình hình hoạt động.
- Hiển thị báo cáo tổng quan, yêu cầu đang chờ duyệt và lịch sử quyết định.
- Không đưa các thao tác vận hành hằng ngày lên màn hình nếu không thuộc quyền Owner.
Manager — Quản lý
- Sidebar tập trung vào menu, kho, nhân viên, ca làm, khách hàng, khuyến mãi, báo cáo và yêu cầu phê duyệt.
- Các trang quản lý ưu tiên bảng dữ liệu, bộ lọc, tìm kiếm và form tạo/cập nhật.
- Có cảnh báo với dữ liệu tồn kho thấp hoặc yêu cầu cần xử lý.
Order — Nhân viên nhận order
- Giao diện ưu tiên tốc độ chọn món.
- Danh mục món và sản phẩm dễ tìm.
- Khu vực tùy chỉnh size, đường, đá, topping và ghi chú phải rõ ràng.
- Tóm tắt đơn và tổng tiền tạm tính luôn dễ quan sát.
- Hạn chế thao tác nhập văn bản nếu có thể dùng lựa chọn nhanh.
Cashier — Nhân viên thu ngân
- Hiển thị danh sách đơn chờ thanh toán rõ ràng.
- Tổng tiền, giảm giá, phương thức thanh toán và tiền khách đưa phải dễ đọc.
- Nút xác nhận thanh toán cần nổi bật nhưng phải có bước kiểm tra thông tin.
- Hiển thị trạng thái thanh toán và kết quả in hóa đơn.
Bartender — Nhân viên pha chế
- Hiển thị danh sách đơn cần pha chế theo thứ tự phù hợp nghiệp vụ.
- Mỗi đơn cần thể hiện mã đơn, món, số lượng, size, đường, đá, topping và ghi chú.
- Nút cập nhật trạng thái đủ lớn để thao tác nhanh.
- Trạng thái cần phân biệt rõ: chờ pha chế, đang pha chế, hoàn thành (dùng đúng tập trạng thái đã có trong dự án).
2.5. Responsive và khả năng sử dụng
- Hỗ trợ tối thiểu desktop và tablet.
- Không để bảng hoặc form tràn khỏi màn hình; có cách hiển thị phù hợp trên màn hình nhỏ.
- Nút thao tác quan trọng có vùng bấm đủ lớn.
- Không đặt các nút nguy hiểm sát nút thao tác thường xuyên.
- Có focus state rõ ràng khi dùng bàn phím.
- Dùng semantic HTML và label gắn với input.
- Đảm bảo độ tương phản chữ/nền dễ đọc.
2.6. Component giao diện dùng chung
Ưu tiên tạo và tái sử dụng các component tương ứng với framework hiện có:
- AppLayout: bố cục tổng thể.
- AppHeader: thanh đầu trang.
- AppSidebar: thanh điều hướng.
- PageHeader: tiêu đề và hành động của trang.
- DataTable: bảng dữ liệu.
- SearchInput: ô tìm kiếm.
- FilterBar: bộ lọc.
- FormField: trường nhập liệu.
- ConfirmDialog: hộp thoại xác nhận.
- StatusBadge: nhãn trạng thái.
- LoadingState: trạng thái đang tải.
- EmptyState: trạng thái chưa có dữ liệu.
- ErrorState: trạng thái lỗi.
- Pagination: phân trang.
Không tạo component dùng chung chỉ để bọc một phần tử đơn giản nếu không đem lại lợi ích tái sử dụng.
3. Cấu trúc dự án
3.1. Nguyên tắc
- Tổ chức code theo kiến trúc MVC đang được dự án sử dụng.
- Phân tách phần dùng chung và phần riêng của từng nghiệp vụ.
- Không để tất cả file trong một thư mục.
- Không tạo nhiều file có cùng trách nhiệm.
- Không đặt file View, Model và Controller lẫn lộn.
- Không tự ý đổi cấu trúc thư mục hiện có nếu chưa thống nhất với nhóm.
3.2. Cấu trúc MVC tham khảo
Cấu trúc dưới đây là ví dụ định hướng, cần điều chỉnh theo framework và repository thực tế:
project/
├── app/
│   ├── Controllers/
│   │   ├── AuthController.php
│   │   ├── OwnerController.php
│   │   ├── ManagerController.php
│   │   ├── OrderController.php
│   │   ├── CashierController.php
│   │   └── BartenderController.php
│   │
│   ├── Models/
│   │   ├── User.php
│   │   ├── Product.php
│   │   ├── Order.php
│   │   ├── OrderDetail.php
│   │   ├── Payment.php
│   │   ├── Employee.php
│   │   └── Inventory.php
│   │
│   ├── Views/
│   │   ├── layouts/
│   │   │   ├── app.php
│   │   │   └── auth.php
│   │   ├── components/
│   │   ├── auth/
│   │   ├── owner/
│   │   ├── manager/
│   │   ├── order/
│   │   ├── cashier/
│   │   └── bartender/
│   │
│   ├── Middleware/
│   │   ├── AuthMiddleware.php
│   │   └── RoleMiddleware.php
│   │
│   └── Services/
│       ├── OrderService.php
│       └── PaymentService.php
│
├── config/
│   └── database.php
│
├── routes/
│   └── web.php
│
├── public/
│   ├── assets/
│   │   ├── css/
│   │   ├── js/
│   │   ├── images/
│   │   └── fonts/
│   └── index.php
│
├── tests/
├── docs/
├── .env.example
└── README.md
Nếu dự án dùng framework có cấu trúc riêng (ví dụ Laravel, ASP.NET, Django hoặc framework khác), hãy giữ cấu trúc chuẩn của framework đó. Không ép cấu trúc ví dụ này vào dự án.
3.3. Quy tắc đặt file theo trách nhiệm
- Controller chỉ điều phối request và response.
- Model chịu trách nhiệm truy cập dữ liệu theo cách dự án đang triển khai.
- View chỉ hiển thị dữ liệu và giao diện.
- Middleware xử lý xác thực hoặc phân quyền dùng chung.
- Service chứa nghiệp vụ phức tạp hoặc quy trình cần phối hợp nhiều Model, nếu dự án có lớp Service.
- Component chứa phần giao diện có thể tái sử dụng.
- CSS/JS riêng của một trang nên được đặt theo module/trang nếu cấu trúc hiện tại hỗ trợ.
- Không tạo file common.php, helper.php hoặc utils.js quá lớn chứa nhiều chức năng không liên quan.
4. Quy tắc đặt tên
4.1. Quy tắc tổng quát
- Dùng tiếng Anh không dấu cho tên file, thư mục, class, biến, hàm, route và database identifier.
- Tên phải mô tả đúng mục đích, tránh tên chung chung như data, temp, abc, handle.
- Không trộn nhiều kiểu viết hoa trong cùng một loại thành phần.
- Không dùng tiếng Việt có dấu hoặc khoảng trắng trong identifier.
- Tên phải nhất quán với code hiện tại và ngôn ngữ/framework đang dùng.
4.2. Quy ước theo loại thành phần
Thành phần	Quy ước đề xuất	Ví dụ
Thư mục	kebab-case hoặc theo framework	order-management/
File PHP class	PascalCase	OrderController.php
Class	PascalCase	OrderService
Hàm/phương thức	camelCase	createOrder()
Biến	camelCase	$orderTotal
Hằng số	UPPER_SNAKE_CASE	MAX_NOTE_LENGTH
CSS class	kebab-case	.order-summary
JavaScript biến/hàm	camelCase	selectedProductId
JavaScript class	PascalCase	OrderForm
Component UI	PascalCase	OrderTable
File component	Theo framework; ưu tiên tên component	OrderTable.jsx
Route URL	chữ thường, kebab-case	/order-management
API endpoint	danh từ số nhiều, nhất quán	/api/orders


Nếu framework có convention chính thức khác, convention của framework được ưu tiên.
4.3. Đặt tên biến
Tên biến cần thể hiện dữ liệu đang lưu:
// Nên dùng
$customerName = "Nguyen Van A";
$orderTotal = 150000;
$paymentStatus = "paid";
$selectedProductId = 12;
$isActive = true;

// Tránh dùng
$a = "Nguyen Van A";
$total = 150000; // quá chung chung nếu có nhiều loại total
$x = "paid";
$data1 = 12;
Quy tắc:
- Biến boolean nên bắt đầu bằng is, has, can, should, ví dụ $isPaid, $hasPermission, $canCancelOrder.
- Biến chứa danh sách nên dùng danh từ số nhiều, ví dụ $orders, $products, $employees.
- Biến ID phải ghi rõ đối tượng, ví dụ $orderId, $customerId, $productId.
- Biến tiền cần nói rõ ý nghĩa, ví dụ $subtotal, $discountAmount, $totalAmount, $changeAmount.
- Không dùng một biến cho nhiều ý nghĩa khác nhau.
- Không đặt tên biến quá ngắn trừ biến đếm cục bộ như $i.
4.4. Đặt tên hàm
Dùng động từ mô tả hành động:
getOrderById()
findCustomerByPhone()
createOrder()
updateOrderStatus()
calculateOrderTotal()
applyPromotion()
processPayment()
approveRequest()
rejectRequest()
Tránh các tên không rõ nghĩa:
process()
handle()
doWork()
check()
getData()
Nếu dùng các tên trên, cần bổ sung đối tượng và mục đích cụ thể, ví dụ checkPaymentStatus() thay vì check().
4.5. Đặt tên Controller, Model và View
Ví dụ:
- OrderController điều phối các request liên quan đến order.
- Order hoặc OrderModel theo convention dự án, chịu trách nhiệm dữ liệu order.
- View đặt theo chức năng, ví dụ orders/index, orders/create, orders/detail.
Không đặt tên Controller theo tên người phụ trách hoặc tên thành viên.
4.6. Đặt tên CSS
Dùng kebab-case, tên theo chức năng và phạm vi component:
.order-card {}
.order-card__title {}
.order-card__total {}
.order-card--completed {}
Có thể dùng BEM như ví dụ trên nếu nhóm thống nhất. Không viết selector quá rộng như div, span, button để định dạng riêng một màn hình vì dễ ảnh hưởng trang khác.
4.7. Đặt tên route/API
Ưu tiên danh từ và HTTP method thể hiện hành động:
GET    /orders
GET    /orders/{id}
POST   /orders
PATCH  /orders/{id}
POST   /orders/{id}/payments
PATCH  /orders/{id}/status
GET    /products
GET    /customers
POST   /approval-requests
PATCH  /approval-requests/{id}/approve
PATCH  /approval-requests/{id}/reject
Tên và cách tổ chức route thực tế cần theo router/framework hiện có. Không đưa thông tin nhạy cảm vào URL.
5. Quy tắc thiết kế form, bảng và trạng thái
Form
- Mỗi input phải có label rõ ràng.
- Đánh dấu trường bắt buộc.
- Hiển thị lỗi cạnh trường tương ứng.
- Giữ dữ liệu người dùng đã nhập khi validation thất bại nếu phù hợp.
- Có trạng thái loading/disabled khi gửi request để tránh gửi lặp.
- Xác nhận trước thao tác có ảnh hưởng lớn.
Bảng dữ liệu
- Có tiêu đề cột rõ ràng.
- Có tìm kiếm/lọc khi danh sách dài và nghiệp vụ cần.
- Có phân trang khi cần.
- Hiển thị trạng thái rỗng, đang tải và lỗi.
- Không hiển thị quá nhiều cột không cần thiết.
- Các thao tác trên từng dòng phải theo quyền.
Trạng thái
- Dùng một tập giá trị trạng thái thống nhất giữa backend và frontend.
- Không tự tạo thêm trạng thái nếu nghiệp vụ chưa thống nhất.
- Màu sắc chỉ hỗ trợ nhận diện; luôn kèm nhãn chữ.
- Không cho frontend tự quyết định chuyển trạng thái nếu backend chưa xác nhận.
6. Quy tắc CSS và JavaScript
- Ưu tiên dùng CSS variables/design tokens cho màu, khoảng cách, bo góc và bóng.
- Tránh viết style inline lặp đi lặp lại.
- Tách CSS theo component hoặc module khi phù hợp.
- Tránh !important trừ trường hợp có lý do kỹ thuật rõ ràng.
- Không nhúng JavaScript nghiệp vụ dài trực tiếp vào HTML/View.
- Không để JavaScript frontend thay thế kiểm tra quyền backend.
- Không lưu secret hoặc thông tin xác thực nhạy cảm trong mã frontend.
- Khi thêm thư viện UI/CSS/JS, kiểm tra dự án đã có thư viện tương đương chưa; không cài thêm nếu chưa cần.
7. Quy trình khi Agent tạo hoặc sửa giao diện
1. Kiểm tra framework, cấu trúc hiện tại và các component đã có.
2. Xác định role sử dụng màn hình và quyền được phép.
3. Tìm màn hình tương tự để tái sử dụng layout và style.
4. Xác định dữ liệu cần hiển thị và nguồn dữ liệu từ Controller.
5. Xây dựng giao diện theo design tokens và component dùng chung.
6. Thiết kế đủ trạng thái: bình thường, loading, empty, error, validation error và success.
7. Kiểm tra desktop và tablet.
8. Kiểm tra các thao tác bằng role được phép và role không được phép.
9. Kiểm tra console, request lỗi và hiển thị dữ liệu.
10. Báo cáo các file đã tạo/sửa và những điểm cần nhóm xác nhận.
8. Checklist trước khi hoàn thành
Giao diện
- [ ] Đúng phong cách chung của No Name.
- [ ] Dùng layout/component chung khi có thể.
- [ ] Hiển thị phù hợp desktop và tablet.
- [ ] Có loading, empty, error và validation state.
- [ ] Nút và menu phù hợp với role.
- [ ] Form có label và thông báo lỗi rõ ràng.
Cấu trúc
- [ ] Đặt file đúng thư mục và đúng trách nhiệm MVC.
- [ ] Không tạo file hoặc component trùng lặp.
- [ ] Không truy vấn database trong View.
- [ ] Không đưa HTML vào Model.
- [ ] Không để Controller chứa toàn bộ nghiệp vụ phức tạp.
Đặt tên
- [ ] Identifier dùng tiếng Anh không dấu.
- [ ] Class dùng PascalCase.
- [ ] Biến và hàm dùng camelCase.
- [ ] Hằng số dùng UPPER_SNAKE_CASE.
- [ ] CSS class dùng kebab-case.
- [ ] Tên biến/hàm mô tả đúng mục đích.
Tích hợp
- [ ] Không tự ý thay đổi database.
- [ ] Backend kiểm tra quyền.
- [ ] Dữ liệu giao diện khớp response backend.
- [ ] Không làm hỏng chức năng hiện có.
- [ ] Đã chạy kiểm tra phù hợp và ghi rõ phần chưa kiểm thử.
Nguyên tắc cuối cùng: Giao diện phải nhất quán, code phải dễ đọc, cấu trúc phải đúng trách nhiệm, tên phải có ý nghĩa. Khi có xung đột giữa tài liệu này và convention/framework hiện tại, hãy giữ convention hiện tại và báo lại thay vì tự ý tái cấu trúc dự án.