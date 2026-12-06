<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Log in - MediBook</title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<div class="card">
  <h1>MediBook</h1>
  <p class="sub">Log in to your account</p>

  <c:if test="${param.registered == '1'}">
    <div class="success">Account created. You can log in now.</div>
  </c:if>
  <c:if test="${not empty error}">
    <div class="error"><c:out value="${error}"/></div>
  </c:if>

  <form method="post" action="${pageContext.request.contextPath}/login">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" required value="<c:out value='${param.email}'/>">

    <label for="password">Password</label>
    <input id="password" name="password" type="password" required>

    <button type="submit">Log in</button>
  </form>
  <p class="alt">New here? <a href="${pageContext.request.contextPath}/register.jsp">Create an account</a></p>
</div>
</body>
</html>
