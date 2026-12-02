/* binnamoo.com — 작은 동작들만 담습니다. */
(function () {
  "use strict";

  /* 모바일 메뉴: 항목을 고르면 닫기 */
  document.querySelectorAll(".mnav__panel a").forEach(function (link) {
    link.addEventListener("click", function () {
      var panel = link.closest("details");
      if (panel) panel.removeAttribute("open");
    });
  });

  /* 프린트 문의: ?work=작품명 으로 들어오면 관심 작품 칸을 채웁니다 */
  var params = new URLSearchParams(window.location.search);
  var work = params.get("work");
  if (work) {
    document.querySelectorAll('form.form input[name="work"]').forEach(function (input) {
      if (!input.value) input.value = work;
    });
  }

  /* 폼 전송 주소(form_endpoint)가 비어 있으면 메일 앱으로 보냅니다 */
  document.querySelectorAll("form.form").forEach(function (form) {
    var endpoint = (form.getAttribute("data-endpoint") || "").trim();
    var email = (form.getAttribute("data-email") || "").trim();
    if (endpoint || !email) return;

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var data = new FormData(form);
      var name = (data.get("name") || "").toString().trim();
      var from = (data.get("email") || "").toString().trim();
      var subject = "프린트 문의" + (data.get("work") ? " — " + data.get("work") : "");
      var body = [
        "이름: " + name,
        "이메일: " + from,
        "관심 작품: " + (data.get("work") || ""),
        "",
        (data.get("message") || "").toString(),
        "",
        "— binnamoo.com 프린트 문의"
      ].join("\n");
      window.location.href =
        "mailto:" + email +
        "?subject=" + encodeURIComponent(subject) +
        "&body=" + encodeURIComponent(body);
    });
  });
})();
