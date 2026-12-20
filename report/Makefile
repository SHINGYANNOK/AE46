.PHONY: all tectonic pdflatex xelatex lualatex clean

all: tectonic

tectonic pdflatex xelatex lualatex:
	bash ./build.sh $@

clean:
	rm -f main.aux main.bbl main.blg main.log main.lof main.lot main.out main.toc main.synctex.gz main.xdv
