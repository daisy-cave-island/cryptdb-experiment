import subprocess
import time
import json

from tqdm import tqdm

from queries import queries

def generate_chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

def get_container_size(name, prefix):
	out = subprocess.run(
	    [*prefix, "sudo", "docker", "container", "inspect", name, "--size"],
    	capture_output=True,
	    text=True,
    	check=True,
	)
	return json.loads(out.stdout)[0]["SizeRw"]


def insert_dump(connection, database, filepath, chunk_size=None, rows=None):
	with open(filepath) as f:
		lines = f.readlines()
		lines[-1] = lines[-1].replace(";", ",")
		
		if rows is not None:
			lines = lines[:rows]
		
		idx = lines[0].find("VALUES ") + 7
		cmd = lines[0][:idx]
		cmd = f"USE {database};" + cmd
		
		lines[0] = lines[0][idx:]
        
		if chunk_size is not None:
			for block in tqdm(generate_chunks(lines, chunk_size), total=(len(lines) + chunk_size - 1) // chunk_size):
				block[0] = cmd + block[0]
				block[-1] = block[-1][:-2] + ";\n"
				query = "".join(block)
				proc = subprocess.run([*connection, "-B"], input=query, text=True, capture_output=True)
				if proc.returncode != 0:
					print(proc.stderr)
		else:
			lines[0] = cmd + lines[0]
			lines[-1] = lines[-1][:-2] + ";\n"
			query = "".join(lines)
			subprocess.run([*connection, "-B"], input=query, text=True, check=True)

def restart_proxy():
	print("restarting proxy...")
	
	subprocess.run([
    	"sudo", "docker", "exec", "-d", "cryptdb-proxy-aws", "bash", "-c",
    	"export PATH=/opt/cryptdb/mysql-src/mysql-proxy-0.8.5/bin:$PATH && ./cdbserver.sh"
	])

	time.sleep(2)
	
def wait_for_connection(connection):
	print("wainting for connection", *connection)
	while True:
		proc = subprocess.run([*connection, "-B"], input="SHOW DATABASES;", text=True, capture_output=True)
		print(proc.stderr)
		if proc.stderr.startswith("ERROR 2013"):
			restart_proxy()
		if proc.returncode == 0:
			break
	print("connection established")

result = dict()

server_address = "63.178.218.17"
proxy_address = "127.0.0.1"
docker_proxy_prefix  = []
docker_server_prefix = ["ssh", "-i", "~/.ssh/key_06.pem", "ec2-user@"+server_address]

server_connection = ["mysql", "-h", server_address, "-uroot", "-pletmein", "-P3307"]
proxy_connection = ["./mysql-cryptdb", "-h", proxy_address, "-uroot", "-pletmein", "-P3400"]

wait_for_connection(server_connection)
wait_for_connection(proxy_connection)

subprocess.run([*proxy_connection, "-B"], input="DROP DATABASE employees_encrypted;", text=True)
subprocess.run([*server_connection, "-B"], input="DROP DATABASE employees;", text=True)

# --- encrypted version ---
print("benchmarking encrypted schema...")
size_before = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)
time_before = time.perf_counter()

subprocess.run([*proxy_connection, "-B"], input="CREATE DATABASE employees_encrypted; USE employees_encrypted;" + open("schema.sql").read(), text=True, check=True)

time_after = time.perf_counter()
size_after = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)


print("benchmarking encrypted insert...")
size_before = size_after
time_before = time.perf_counter()

#connection, database, filepath, chunk_size=None, rows=None
insert_dump(proxy_connection, "employees_encrypted", "data/load_departments.dump", chunk_size=1000)
insert_dump(proxy_connection, "employees_encrypted", "data/load_employees.dump", chunk_size=1000)
insert_dump(proxy_connection, "employees_encrypted", "data/load_dept_emp.dump", chunk_size=1000)
insert_dump(proxy_connection, "employees_encrypted", "data/load_dept_manager.dump", chunk_size=1000)
insert_dump(proxy_connection, "employees_encrypted", "data/load_titles.dump", chunk_size=1000)
insert_dump(proxy_connection, "employees_encrypted", "data/load_salaries1.dump", chunk_size=1000, rows=10000)

# adding results
time_after = time.perf_counter()
size_after = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)
result["encrypted_insert_time"] = time_after - time_before
result["encrypted_insert_size_server"] = size_after[0] - size_before[0]
result["encrypted_insert_size_proxy"]  = size_after[1] - size_before[1]


print("benchmarking encrypted select...")
for name in queries:
	print(name)
	time_before = time.perf_counter()	    
	proc = subprocess.run([*proxy_connection, "-B"], input="USE employees_encrypted;"+queries[name], text=True, capture_output=True)	
	time_after = time.perf_counter()
	if proc.returncode == 0:
		result["encrypted_select_" + name + "_time"]  = time_after - time_before
		result["encrypted_select_" + name + "_result"]  = proc.stdout
		print(proc.stdout)
	else:
		print("query failed")
		print(proc.stderr)
		result["encrypted_select_" + name + "_time"]  = -1
		result["encrypted_select_" + name + "_result"] = proc.stderr
		if "ERROR 2013" in proc.stderr:
			restart_proxy()
			time.sleep(1)


# --- unencrypted version ---

print("benchmarking unencrypted schema...")
size_before = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)
time_before = time.perf_counter()

subprocess.run([*server_connection, "-B"], input="CREATE DATABASE employees; USE employees;" + open("schema.sql").read(), text=True, check=True)

# adding results
time_after = time.perf_counter()
size_after = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)
result["unencrypted_schema_time"] = time_after - time_before
result["unencrypted_schema_size_server"] = size_after[0] - size_before[0]
result["unencrypted_schema_size_proxy"]  = size_after[1] - size_before[1]


print("benchmarking unencrypted insert...")
size_before = size_after
time_before = time.perf_counter()

insert_dump(server_connection, "employees", "data/load_departments.dump")
insert_dump(server_connection, "employees", "data/load_employees.dump")
insert_dump(server_connection, "employees", "data/load_dept_emp.dump")
insert_dump(server_connection, "employees", "data/load_dept_manager.dump")
insert_dump(server_connection, "employees", "data/load_titles.dump",)
insert_dump(server_connection, "employees", "data/load_salaries1.dump", rows=10000)

# adding results
time_after = time.perf_counter()
size_after = get_container_size("cryptdb", docker_server_prefix), get_container_size("cryptdb-proxy", docker_proxy_prefix)
result["unencrypted_insert_time"] = time_after - time_before
result["unencrypted_insert_size_server"] = size_after[0] - size_before[0]
result["unencrypted_insert_size_proxy"]  = size_after[1] - size_before[1]

print("benchmarking unencrypted select...")
for name in queries:
	print(name)

	time_before = time.perf_counter()
	proc = subprocess.run([*server_connection, "-B"], input="USE employees;"+queries[name], text=True, capture_output=True)	
	time_after = time.perf_counter()

	if proc.returncode == 0:
		result["unencrypted_select_" + name + "_time"]  = time_after - time_before
		result["unencrypted_select_" + name + "_result"]  = proc.stdout
		print(proc.stdout)
	else:
		print("query failed")
		result["unencrypted_select_" + name + "_time"]  = -1
		result["unencrypted_select_" + name + "_result"] = "error"

print(result)
with open("result.json", "w") as f:
    json.dump(result, f, indent=4, sort_keys=False)