<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<% String clinicName = com.medibook.Config.CLINIC_NAME; %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Doctor dashboard - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
    &middot; <a href="${pageContext.request.contextPath}/doctors">Doctors</a>
    &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
</header>

<main class="panel">
  <h1>Doctor dashboard</h1>
  <p class="sub">Pick a doctor and a date to see that day's appointments.</p>

  <c:if test="${not empty done}">
    <div class="success">Appointment #<c:out value="${done}"/> was marked completed.</div>
  </c:if>

  <form class="filter" method="get" action="${pageContext.request.contextPath}/doctor">
    <div>
      <label for="doctor_id">Doctor</label>
      <select id="doctor_id" name="doctor_id" required>
        <option value="">Choose a doctor</option>
        <c:forEach var="d" items="${doctors}">
          <option value="${d.doctorId}" ${d.doctorId == doctorId ? 'selected' : ''}>
            <c:out value="${d.name}"/> (<c:out value="${d.specialty}"/>)
          </option>
        </c:forEach>
      </select>
    </div>
    <div>
      <label for="date">Date</label>
      <input type="date" id="date" name="date" value="<c:out value='${date}'/>" required>
    </div>
    <button type="submit">Show appointments</button>
  </form>

  <c:if test="${searched}">
    <c:choose>
      <c:when test="${empty appointments}">
        <p class="sub">No appointments for this doctor on <c:out value="${date}"/>.</p>
      </c:when>
      <c:otherwise>
        <table class="grid">
          <thead>
          <tr>
            <th>Time</th>
            <th>Appointment</th>
            <th>Patient</th>
            <th>Reason</th>
            <th>Status</th>
            <th></th>
          </tr>
          </thead>
          <tbody>
          <c:forEach var="a" items="${appointments}">
            <tr>
              <td><c:out value="${a.time}"/></td>
              <td>#<c:out value="${a.appointmentId}"/></td>
              <td><c:out value="${a.patientName}"/></td>
              <td><c:out value="${a.reason}"/></td>
              <td><span class="status status-${a.status}"><c:out value="${a.status}"/></span></td>
              <td>
                <c:if test="${a.status == 'CONFIRMED'}">
                  <form class="inline-form" method="post" action="${pageContext.request.contextPath}/doctor">
                    <input type="hidden" name="appointment_id" value="${a.appointmentId}">
                    <input type="hidden" name="doctor_id" value="${doctorId}">
                    <input type="hidden" name="date" value="<c:out value='${date}'/>">
                    <button type="submit">Mark completed</button>
                  </form>
                </c:if>
              </td>
            </tr>
          </c:forEach>
          </tbody>
        </table>
      </c:otherwise>
    </c:choose>
  </c:if>
</main>
</body>
</html>
