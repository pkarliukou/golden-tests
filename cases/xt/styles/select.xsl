<?xml version="1.0"?>
<!-- select: золотой эквивалент styles/select.sxl (мотив dbonerow).
     © Корлюков Павел Николаевич (Pavel Karliukou), 2026. -->
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:output method="xml" omit-xml-declaration="yes" encoding="UTF-8"/>
  <xsl:strip-space elements="*"/>
  <xsl:template match="/">
    <xsl:apply-templates/>
  </xsl:template>
  <xsl:template match="doc" priority="1">
    <rec><xsl:apply-templates/></rec>
  </xsl:template>
  <xsl:template match="row[id='0432']" priority="2">
    <who><xsl:value-of select="firstname"/></who>
    <sur><xsl:value-of select="lastname"/></sur>
    <where><xsl:value-of select="city"/></where>
  </xsl:template>
  <xsl:template match="row" priority="1"/>
  <xsl:template match="text()"/>
</xsl:stylesheet>
