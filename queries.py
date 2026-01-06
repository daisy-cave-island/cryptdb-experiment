queries = { "managers": # current department managers
"""
SELECT d.dept_name, e.first_name, e.last_name
FROM dept_manager dm
JOIN employees e ON dm.emp_no = e.emp_no
JOIN departments d ON dm.dept_no = d.dept_no
WHERE dm.to_date = '9999-01-01';
""",
"oldies": # the 10 oldest employees still working (in a departement)
"""
SELECT first_name, last_name, birth_date
FROM employees e	
JOIN dept_emp de ON e.emp_no = de.emp_no
WHERE de.to_date = '9999-01-01'
ORDER BY birth_date
LIMIT 10;
""",
"switchers": # employees that have worked in/for more than one departement and have had >=3 different roles
"""
SELECT e.first_name,
       e.last_name,
       GROUP_CONCAT(
           DISTINCT CONCAT(t.title, ' (', t.from_date, ' to ', t.to_date, ')')
           ORDER BY t.from_date
           SEPARATOR ', '
       ) AS all_titles_with_dates
FROM employees e
JOIN dept_emp de ON e.emp_no = de.emp_no
JOIN titles t ON e.emp_no = t.emp_no
GROUP BY e.emp_no, e.first_name, e.last_name
HAVING COUNT(DISTINCT t.title) >= 3           -- promoted at least 3 times
   AND COUNT(DISTINCT de.dept_no) >= 2       -- swapped departments
   AND MAX(t.to_date) = '9999-01-01'         -- still employed
ORDER BY e.last_name
LIMIT 10;
""",
"average hire":
"""
SELECT AVG(TIMESTAMPDIFF(YEAR, birth_date, hire_date)) AS avg_hire_age
FROM employees;
""",
"LIKE":
"""
SELECT e.*
FROM employees e
JOIN titles t ON e.emp_no = t.emp_no
WHERE e.gender = 'F'
  AND e.first_name LIKE 'Ann%'
  AND t.title = 'Senior Engineer'
  AND t.to_date = '9999-01-01'
  AND e.birth_date > '1961-01-01';
LIMIT 10;
""",
"aggregate A":
"""
SELECT COUNT(salary), SUM(salary), AVG(salary), MIN(salary), MAX(salary) 
FROM salaries 
WHERE to_date = '9999-01-01';
""",
"aggregate B":
"""
SELECT (SUM(salary)/COUNT(salary)) 
FROM salaries 
WHERE to_date = '9999-01-01';
"""
}