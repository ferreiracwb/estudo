from insider_b3.pipeline import run_pipeline


if __name__ == "__main__":
    outputs = run_pipeline()
    for name, path in outputs.items():
        print(f"{name}: {path}")
