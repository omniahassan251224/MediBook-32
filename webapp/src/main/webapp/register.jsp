<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Register - MediBook</title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<div class="card">
  <h1>Create an account</h1>
  <p class="sub">Register to book your appointments</p>

  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <form method="post" action="${pageContext.request.contextPath}/register">
    <label for="name">Full name</label>
    <input id="name" name="name" type="text" required value="<c:out value='${param.name}'/>">

    <label for="email">Email</label>
    <input id="email" name="email" type="email" required value="<c:out value='${param.email}'/>">

    <label for="phone">Phone (11 digits, starts with 01)</label>
    <input id="phone" name="phone" type="text" required pattern="01[0-9]{9}" maxlength="11"
           value="<c:out value='${param.phone}'/>">

    <label for="password">Password (at least 6 characters)</label>
    <input id="password" name="password" type="password" required minlength="6">

    <label for="plan">Insurance plan</label>
    <select id="plan" name="insurance_plan_code">
      <option value="">None</option>
      <option value="BASIC" ${param.insurance_plan_code == 'BASIC' ? 'selected' : ''}>BASIC</option>
      <option value="GOLD"  ${param.insurance_plan_code == 'GOLD'  ? 'selected' : ''}>GOLD</option>
      <option value="STAFF" ${param.insurance_plan_code == 'STAFF' ? 'selected' : ''}>STAFF</option>
    </select>

    <button type="submit">Register</button>
  </form>
  <p class="alt">Already have an account? <a href="${pageContext.request.contextPath}/login.jsp">Log in</a></p>
</div>
</body>
</html>
