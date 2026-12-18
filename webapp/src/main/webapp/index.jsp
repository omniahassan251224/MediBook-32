<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Doctors - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/doctor">Doctor dashboard</a>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <h1>Our doctors</h1>
  <p class="sub">Pick a doctor to see the free slots.</p>

  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <form class="filter" method="get" action="${pageContext.request.contextPath}/doctors">
    <label for="specialty">Specialty</label>
    <select id="specialty" name="specialty">
      <option value="">All specialties</option>
      <c:forEach var="s" items="${specialties}">
        <option value="${s}" ${s == specialty ? 'selected' : ''}>${s}</option>
      </c:forEach>
    </select>
    <button type="submit">Filter</button>
  </form>

  <c:choose>
    <c:when test="${empty doctors}">
      <p class="sub">No doctors found for this specialty.</p>
    </c:when>
    <c:otherwise>
      <table class="grid">
        <thead>
        <tr>
          <th>Doctor</th>
          <th>Specialty</th>
          <th>Consultation fee</th>
          <th>Room</th>
          <th></th>
        </tr>
        </thead>
        <tbody>
        <c:forEach var="d" items="${doctors}">
          <tr>
            <td><c:out value="${d.name}"/></td>
            <td><c:out value="${d.specialty}"/></td>
            <td><c:out value="${d.fee}"/></td>
            <td><c:out value="${d.room}"/></td>
            <td><a href="${pageContext.request.contextPath}/slots?doctor_id=${d.doctorId}">View free slots</a></td>
          </tr>
        </c:forEach>
        </tbody>
      </table>
    </c:otherwise>
  </c:choose>
</main>
</body>
</html>
