<%@ page contentType="text/html;charset=UTF-8" language="java" isErrorPage="true" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%--
  error.jsp: one friendly error page for the whole app.

  1. A servlet forwards here with request attributes:
       error   = the service's error.message (or the "temporarily unavailable" text)
       backUrl = where the "Back" link goes (optional)
  2. Tomcat also shows this page for a wrong URL (404) or an unexpected
     exception (500), see web.xml. The user never sees a Java stack trace.
--%>
<%
    String clinicName = com.medibook.Config.CLINIC_NAME;

    String message = (String) request.getAttribute("error");
    if (message == null || message.isBlank()) {
        int status = pageContext.getErrorData().getStatusCode();
        message = (status == 404)
                ? "The page you asked for does not exist."
                : "Something went wrong. Please try again.";
    }
    request.setAttribute("message", message);

    if (request.getAttribute("backUrl") == null) {
        request.setAttribute("backUrl", request.getContextPath() + "/doctors");
    }
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Error - <%= clinicName %></title>
  <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
</head>
<body>
<header class="topbar">
  <span class="brand"><%= clinicName %></span>
  <c:if test="${not empty sessionScope.patient_id}">
    <span class="who">Welcome, <c:out value="${sessionScope.patient_name}"/>
      &middot; <a href="${pageContext.request.contextPath}/logout">Log out</a></span>
  </c:if>
</header>

<main class="panel">
  <h1>Sorry, we could not do that</h1>
  <div class="error"><c:out value="${message}"/></div>
  <a class="back" href="<c:out value='${backUrl}'/>">&larr; Back</a>
</main>
</body>
</html>
