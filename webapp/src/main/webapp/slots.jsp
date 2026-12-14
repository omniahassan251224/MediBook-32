<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Free slots - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <c:if test="${not empty doctor}">
    <h1><c:out value="${doctor.name}"/></h1>
    <p class="sub">
      <c:out value="${doctor.specialty}"/>
      <c:if test="${not empty doctor.room}"> &middot; Room <c:out value="${doctor.room}"/></c:if>
      &middot; <c:out value="${doctor.fee}"/>
    </p>

    <form class="filter" method="get" action="${pageContext.request.contextPath}/slots">
      <input type="hidden" name="doctor_id" value="${doctor.doctorId}">
      <label for="date">Date</label>
      <input id="date" type="date" name="date" value="<c:out value='${date}'/>">
      <button type="submit">Show slots</button>
    </form>

    <c:choose>
      <c:when test="${empty slotsByDate}">
        <p class="sub">No available slots<c:if test="${not empty date}"> on <c:out value="${date}"/></c:if>.</p>
      </c:when>
      <c:otherwise>
        <c:forEach var="day" items="${slotsByDate}">
          <section class="day">
            <h2><c:out value="${day.key}"/></h2>
            <div class="times">
              <c:forEach var="slot" items="${day.value}">
                <a class="slot" href="${pageContext.request.contextPath}/book?doctor_id=${doctor.doctorId}&amp;slot_id=${slot.slotId}"><c:out value="${slot.time}"/> <em>Book</em></a>
              </c:forEach>
            </div>
          </section>
        </c:forEach>
      </c:otherwise>
    </c:choose>
  </c:if>

  <a class="back" href="${pageContext.request.contextPath}/doctors">&larr; Back to doctors</a>
</main>
</body>
</html>
