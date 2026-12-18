<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>My appointments - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <h1>My appointments</h1>

  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>
  <c:if test="${not empty message}">
    <p class="sub" style="color:green;font-weight:bold"><c:out value="${message}"/></p>
  </c:if>

  <c:choose>
    <c:when test="${empty appointments}">
      <p class="sub">You have no appointments yet.</p>
    </c:when>
    <c:otherwise>
      <table style="width:100%;border-collapse:collapse">
        <tr style="text-align:left">
          <th>#</th><th>Doctor</th><th>Date</th><th>Time</th><th>Reason</th><th>Status</th><th></th>
        </tr>
        <c:forEach var="a" items="${appointments}">
          <tr>
            <td><c:out value="${a.id}"/></td>
            <td><c:out value="${a.doctorName}"/></td>
            <td><c:out value="${a.date}"/></td>
            <td><c:out value="${a.time}"/></td>
            <td><c:out value="${a.reason}"/></td>
            <td><c:out value="${a.status}"/></td>
            <td style="white-space:nowrap">
              <c:if test="${a.canCancel}">
                <form class="inline-form" method="post" action="${pageContext.request.contextPath}/cancel" style="display:inline-block;margin:0">
                  <input type="hidden" name="appointment_id" value="${a.id}">
                  <button type="submit">Cancel</button>
                </form>
              </c:if>
              <c:if test="${a.canReschedule}">
                <a class="slot" style="padding:6px 12px;margin-left:6px" href="${pageContext.request.contextPath}/reschedule?appointment_id=${a.id}">Reschedule</a>
              </c:if>
            </td>
          </tr>
        </c:forEach>
      </table>
    </c:otherwise>
  </c:choose>

  <a class="back" href="${pageContext.request.contextPath}/doctors">&larr; Back to doctors</a>
</main>
</body>
</html>