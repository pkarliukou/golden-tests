<?xml version="1.0"?>
<!-- columns: золотой эквивалент styles/columns.sxl (мотив creation:
     <column name="{name(.)}" value="{.}"/>). -->
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:output method="xml" omit-xml-declaration="yes" encoding="UTF-8"/>
  <xsl:strip-space elements="*"/>
  <xsl:template match="/">
    <xsl:apply-templates/>
  </xsl:template>
  <xsl:template match="table" priority="1">
    <table><xsl:apply-templates/></table>
  </xsl:template>
  <xsl:template match="row" priority="1">
    <row><xsl:apply-templates/></row>
  </xsl:template>
  <xsl:template match="*[not(*)]" priority="0.5">
    <column name="{name()}" value="{.}"/>
  </xsl:template>
  <xsl:template match="text()"/>
</xsl:stylesheet>
