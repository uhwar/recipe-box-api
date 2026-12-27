from app import create_app

app1 = create_app()
app2 = create_app()


print(app1 is app2)
print(id(app1), id(app2))