"""Paso 8 (opcional pero recomendado): publica las tablas como Iceberg en el lago.

Por qué: en la demo se muestra que el Cliente 360 y los scores viven en el lago
como tablas Iceberg gobernadas (Ranger, Atlas) y se consultan desde Hue con
Impala. La app sigue leyendo los Parquet del proyecto para responder rápido.

Requisitos: sesión de CAI con Spark habilitado (Spark 3 runtime addon) y la
conexión Spark del ambiente. Ver GUIA_CONSTRUCCION.md, Fase 3.
Uso (el bucket es el del ambiente; aparece en el error de S3 o en el Data Lake):
  DEMO_S3_BUCKET=s3a://<bucket-del-ambiente> python pipeline/08_publicar_iceberg.py
Variable opcional DEMO_DB para cambiar la base (por defecto telco_demo).
"""
import os
import sys
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

from retencion import datos

DB = os.environ.get("DEMO_DB", "telco_demo")
TABLAS = ["perfil_clientes", "uso_mensual", "recargas", "tickets_falla", "campana_piloto",
          "cliente_360", "scores_clientes", "mensajes_app"]

from pyspark.sql import SparkSession

# Los executors de Spark en CAI no traen Iceberg en su classpath: hay que enviarles los jars
# que vienen en el runtime (/opt/spark/optional-lib). Sin esto: ClassNotFoundException SparkWrite$WriterFactory
# Se usan los nombres sin versión (el runtime trae además copias con versión; cargar ambas duplica clases).
LIB = "/opt/spark/optional-lib"
JARS = [f"{LIB}/iceberg-spark-runtime.jar", f"{LIB}/iceberg-hive-runtime.jar"]
faltan = [j for j in JARS if not os.path.exists(j)]
if faltan:
    sys.exit(f"No se encontraron {faltan}. Revise: ls {LIB} | grep -i iceberg")
print("Jars de Iceberg:", JARS)

# Con RAZ, los executors firman cada petición a S3 con un delegation token que el driver
# solo pide para los buckets listados aquí. Sin esto: RazS3ClientCredentialsException 401.
BUCKET = os.environ.get("DEMO_S3_BUCKET", "").rstrip("/")
if not BUCKET.startswith("s3a://"):
    sys.exit("Defina el bucket del ambiente, ej.: DEMO_S3_BUCKET=s3a://mi-bucket python pipeline/08_publicar_iceberg.py")
print("Bucket con delegation token:", BUCKET)

spark = (SparkSession.builder.appName("telco-demo-iceberg")
         .config("spark.jars", ",".join(JARS))
         .config("spark.kerberos.access.hadoopFileSystems", BUCKET)
         .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")
         .config("spark.sql.catalog.spark_catalog", "org.apache.iceberg.spark.SparkSessionCatalog")
         .config("spark.sql.catalog.spark_catalog.type", "hive")
         .getOrCreate())

spark.sql(f"CREATE DATABASE IF NOT EXISTS {DB}")
for t in TABLAS:
    if not datos.ruta(t).exists():
        print(f"  (se omite {t}: no existe)")
        continue
    pdf = datos.leer(t)
    for c in pdf.select_dtypes(include=["datetime64[ns]"]).columns:
        pdf[c] = pdf[c].dt.strftime("%Y-%m-%d")
    sdf = spark.createDataFrame(pdf)
    (sdf.writeTo(f"{DB}.{t}").using("iceberg")
        .tableProperty("write.parquet.compression-codec", "zstd").createOrReplace())
    print(f"  {DB}.{t}: {sdf.count():,} filas")

spark.sql(f"SHOW TABLES IN {DB}").show(truncate=False)
spark.stop()
