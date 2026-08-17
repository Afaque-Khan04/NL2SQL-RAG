import React, { useMemo, useRef, forwardRef, useImperativeHandle } from 'react';
import { AgGridReact } from 'ag-grid-react';
import { Table, Inbox } from 'lucide-react';

/**
 * Intelligent Column Type Sniffer & Formatter.
 * Formats currency, quantities, dates, and keeps IDs as raw identifiers.
 */
function getColumnFormatter(fieldName) {
  const name = fieldName.toLowerCase();

  // 1. Currency Fields -> $1,234.56
  if (/price|revenue|totaldue|subtotal|linetotal|cost|spend|amount|salesytd/i.test(name)) {
    return (params) => {
      if (params.value == null || params.value === '') return '-';
      const num = Number(params.value);
      if (isNaN(num)) return params.value;
      return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(num);
    };
  }

  // 2. Quantities & Inventory Counts -> 1,234 (integers)
  if (/qty|quantity|count|stock/i.test(name)) {
    return (params) => {
      if (params.value == null || params.value === '') return '-';
      const num = Number(params.value);
      if (isNaN(num)) return params.value;
      return new Intl.NumberFormat('en-US').format(num);
    };
  }

  // 3. Distance / Vector Similarity Scores -> 0.1234
  if (/distance|score|similarity/i.test(name)) {
    return (params) => {
      if (params.value == null) return '-';
      const num = Number(params.value);
      return isNaN(num) ? params.value : num.toFixed(4);
    };
  }

  // 4. Dates -> YYYY-MM-DD
  if (/date|time/i.test(name)) {
    return (params) => {
      if (!params.value) return '-';
      try {
        const d = new Date(params.value);
        return isNaN(d.getTime()) ? params.value : d.toLocaleDateString();
      } catch {
        return params.value;
      }
    };
  }

  // 5. Default -> Raw value
  return (params) => (params.value != null ? params.value : '-');
}

const DataGrid = forwardRef(({ rawResults, intent }, ref) => {
  const gridRef = useRef(null);

  // Expose CSV export method to parent component
  useImperativeHandle(ref, () => ({
    exportCsv: () => {
      if (!rowData || rowData.length === 0) return;
      const headers = Object.keys(rowData[0]);
      const csvContent = [
        headers.join(','),
        ...rowData.map((row) =>
          headers
            .map((field) => {
              const val = row[field] ?? '';
              const stringVal = String(val).replace(/"/g, '""');
              return `"${stringVal}"`;
            })
            .join(',')
        ),
      ].join('\n');

      const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.setAttribute('href', url);
      link.setAttribute('download', `sql_query_export_${new Date().toISOString().slice(0, 10)}.csv`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    },
  }));

  // Normalize results (flatten nested metadata if semantic search)
  const rowData = useMemo(() => {
    if (!rawResults || !Array.isArray(rawResults) || rawResults.length === 0) {
      return [];
    }

    // If semantic search with document/metadata wrapper
    if (intent !== 'structured' && rawResults[0]?.metadata) {
      return rawResults.map((item) => ({
        document: item.document || '',
        distance: item.distance != null ? item.distance : null,
        ...(item.metadata || {}),
      }));
    }

    return rawResults;
  }, [rawResults, intent]);

  // Dynamically generate column definitions from first record
  const columnDefs = useMemo(() => {
    if (rowData.length === 0) return [];

    const keys = Object.keys(rowData[0]);

    return keys.map((key, index) => {
      const isFirst = index === 0;
      const isNumeric = typeof rowData[0][key] === 'number';

      return {
        field: key,
        headerName: key
          .replace(/([A-Z])/g, ' $1')
          .replace(/^./, (str) => str.toUpperCase())
          .trim(),
        sortable: true,
        filter: isNumeric ? 'agNumberColumnFilter' : 'agTextColumnFilter',
        resizable: true,
        valueFormatter: getColumnFormatter(key),
        cellClass: isNumeric ? 'font-mono text-right' : 'text-left',
        headerClass: isNumeric ? 'text-right' : 'text-left',
        flex: key.length > 20 || key === 'document' ? 2 : 1,
        minWidth: 130,
        pinned: isFirst && key.toLowerCase().includes('id') ? 'left' : null,
      };
    });
  }, [rowData]);

  const defaultColDef = useMemo(
    () => ({
      sortable: true,
      filter: true,
      resizable: true,
      floatingFilter: false,
    }),
    []
  );

  if (rowData.length === 0) {
    return (
      <div className="w-full bg-slate-900/40 border border-slate-800 rounded-2xl p-12 flex flex-col items-center justify-center text-center text-slate-400">
        <div className="p-3 bg-slate-800/80 rounded-2xl text-slate-500 mb-3">
          <Inbox className="w-8 h-8" />
        </div>
        <h3 className="text-sm font-semibold text-slate-300">No Records to Display</h3>
        <p className="text-xs text-slate-500 mt-1 max-w-sm">
          Run a natural language or voice query above to retrieve and explore data.
        </p>
      </div>
    );
  }

  return (
    <div className="w-full bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-2xl">
      <div className="ag-theme-quartz-dark" style={{ height: '520px', width: '100%' }}>
        <AgGridReact
          ref={gridRef}
          rowData={rowData}
          columnDefs={columnDefs}
          defaultColDef={defaultColDef}
          pagination={true}
          paginationPageSize={25}
          paginationPageSizeSelector={[25, 50, 100, 250]}
          animateRows={true}
          rowSelection="multiple"
          suppressCellFocus={false}
          enableCellTextSelection={true}
        />
      </div>
    </div>
  );
});

export default DataGrid;
