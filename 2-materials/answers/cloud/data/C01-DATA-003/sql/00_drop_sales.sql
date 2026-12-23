-- 作り直すとき。Iceberg の表（is_external = false）は、DROP するとデータのファイルも消える
DROP TABLE IF EXISTS uitho_sakura.sales;
