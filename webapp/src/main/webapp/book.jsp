<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Book appointment - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <h1>Booking summary</h1>
  <p class="sub">Check the details and the price, then confirm your appointment.</p>

  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <c:if test="${not empty quote}">
    <table class="grid summary">
      <tr><th>Doctor</th><td><c:out value="${doctor.name}"/> (<c:out value="${doctor.specialty}"/>)</td></tr>
      <tr><th>Room</th><td><c:out value="${doctor.room}"/></td></tr>
      <tr><th>Date</th><td><c:out value="${slot.date}"/></td></tr>
      <tr><th>Time</th><td><c:out value="${slot.time}"/></td></tr>
    </table>

    <h2 class="section">Price breakdown</h2>
    <table class="grid summary">
      <tr><th>Consultation fee</th><td class="num"><c:out value="${quote.consultationFee}"/></td></tr>
      <tr><th>Loyalty discount</th><td class="num">- <c:out value="${quote.loyaltyDiscount}"/></td></tr>
      <tr><th>Insurance (<c:out value="${quote.insurancePlan}"/>)</th><td class="num">- <c:out value="${quote.insuranceCovered}"/></td></tr>
      <tr><th>Booking fee</th><td class="num">+ <c:out value="${quote.bookingFee}"/></td></tr>
      <tr class="total"><th>Total to pay</th><td class="num"><c:out value="${quote.total}"/></td></tr>
    </table>

    <form method="post" action="${pageContext.request.contextPath}/confirm">
      <input type="hidden" name="doctor_id" value="${doctor.doctorId}">
      <input type="hidden" name="slot_id" value="${slot.slotId}">
      <label for="reason">Reason for the visit</label>
      <input id="reason" type="text" name="reason" maxlength="255" required>
      <button type="submit">Confirm booking</button>
    </form>
  </c:if>

  <a class="back" href="${pageContext.request.contextPath}/doctors">&larr; Back to doctors</a>
</main>
</body>
</html>
