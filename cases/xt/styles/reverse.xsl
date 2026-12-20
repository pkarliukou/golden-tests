<?xml version="1.0"?>
<!-- reverse: золотой эквивалент styles/reverse.sxl (мотив backwards).
     © Корлюков Павел Николаевич (Pavel Karliukou), 2026. -->
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:output method="xml" omit-xml-declaration="yes" encoding="UTF-8"/>
  <xsl:strip-space elements="*"/>
  <xsl:template match="/">
    <xsl:apply-templates/>
  </xsl:template>
  <xsl:template match="doc" priority="1">
    <out>
      <xsl:for-each select="node()">
        <xsl:sort select="position()" data-type="number" order="descending"/>
        <xsl:apply-templates select="."/>
      </xsl:for-each>
    </out>
  </xsl:template>
  <xsl:template match="*" priority="0">
    <xsl:element name="{name()}">
      <xsl:for-each select="node()">
        <xsl:sort select="position()" data-type="number" order="descending"/>
        <xsl:apply-templates select="."/>
      </xsl:for-each>
    </xsl:element>
  </xsl:template>
  <xsl:template match="text()"><xsl:value-of select="."/></xsl:template>
</xsl:stylesheet>
