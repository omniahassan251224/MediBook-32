<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Reschedule appointment - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/my-appointments">My appointments</a>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <h1>Reschedule appointment #<c:out value="${appointmentId}"/></h1>
  <p class="sub">
    Doctor: <strong><c:out value="${doctorName}"/></strong> &middot;
    pick a new free slot with the same doctor. The invoice does not change.
  </p>

  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <c:choose>
    <c:when test="${empty slotsByDate}">
      <p class="sub">There are no other free slots for this doctor right now.</p>
    </c:when>
    <c:otherwise>
      <c:forEach var="day" items="${slotsByDate}">
        <section class="day">
          <h2><c:out value="${day.key}"/></h2>
          <div class="times">
            <c:forEach var="slot" items="${day.value}">
              <form class="inline-form" method="post" action="${pageContext.request.contextPath}/reschedule">
                <input type="hidden" name="appointment_id" value="${appointmentId}">
                <input type="hidden" name="new_slot_id" value="${slot.slotId}">
                <button type="submit"><c:out value="${slot.time}"/> &middot; Reschedule</button>
              </form>
            </c:forEach>
          </div>
        </section>
      </c:forEach>
    </c:otherwise>
  </c:choose>

  <a class="back" href="${pageContext.request.contextPath}/my-appointments">&larr; Back to my appointments</a>
</main>
</body>
</html>
