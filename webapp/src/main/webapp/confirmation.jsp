<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Booking confirmation - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <c:choose>
    <c:when test="${not empty booking}">
      <h1>Appointment confirmed</h1>
      <p class="sub">Your booking is saved. Keep your appointment number.</p>

      <table class="grid summary">
        <tr><th>Appointment number</th><td>#<c:out value="${booking.appointmentId}"/></td></tr>
        <tr><th>Status</th><td><c:out value="${booking.status}"/></td></tr>
        <tr><th>Doctor</th><td><c:out value="${booking.doctorName}"/></td></tr>
        <tr><th>Room</th><td><c:out value="${booking.room}"/></td></tr>
        <tr><th>Date</th><td><c:out value="${booking.date}"/></td></tr>
        <tr><th>Time</th><td><c:out value="${booking.time}"/></td></tr>
        <tr class="total"><th>Total to pay</th><td class="num"><c:out value="${booking.total}"/></td></tr>
        <tr>
          <th>Notification</th>
          <td>
            <c:choose>
              <c:when test="${booking.notification == 'SENT'}">Email and SMS sent</c:when>
              <c:otherwise>Could not be sent now, your booking is still confirmed</c:otherwise>
            </c:choose>
          </td>
        </tr>
      </table>
    </c:when>
    <c:otherwise>
      <h1>Booking failed</h1>
      <div class="error"><c:out value="${error}"/></div>
      <c:if test="${not empty doctorId}">
        <a class="back" href="${pageContext.request.contextPath}/slots?doctor_id=${doctorId}">&larr; Pick another slot</a><br>
      </c:if>
    </c:otherwise>
  </c:choose>

  <a class="back" href="${pageContext.request.contextPath}/doctors">&larr; Back to doctors</a>
</main>
</body>
</html>
