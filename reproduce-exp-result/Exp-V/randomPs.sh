dataFile=$1
graphFile=$2
sampleNum=$3
batNum=$4

python3 ./randomNum.py $dataFile $graphFile query/private.txt query/query.txt ./query/ $sampleNum $batNum
