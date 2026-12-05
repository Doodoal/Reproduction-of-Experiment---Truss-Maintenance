# Regenerate queries for N = repeat.txt and rebuild ONLY the sample index.
# Leaves <Dataset>.myG and <Dataset>.log (indexing time) untouched.
datasets=(Deezer Amazon DBLP Skitter Patents Pokec LJ Orkut Wise)
batNum=$(cat ../repeat.txt)

for dataset in ${datasets[@]}
do
	echo "$(date '+%H:%M:%S')  $dataset: generating $batNum queries"
	rm -rf $dataset"_query" && mkdir $dataset"_query"
	./randomPs.sh $dataset".txt" $dataset"_sample.txt" $batNum $dataset"_query" >/dev/null
	echo "$(date '+%H:%M:%S')  $dataset: rebuilding sample index"
	./G2Ours.sh $dataset"_sample.txt" $dataset"_sample.myG" >/dev/null
	echo "$(date '+%H:%M:%S')  $dataset: $(ls $dataset"_query" | grep -c '^private_[0-9]') query sets"
done