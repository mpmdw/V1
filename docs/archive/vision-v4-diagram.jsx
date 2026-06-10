import React, { useState } from 'react';

const KnowledgeGraphArchitecture = () => {
  const [activeTab, setActiveTab] = useState('pipeline');
  const [expandedEdition, setExpandedEdition] = useState(null);

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-gray-100 p-8 font-sans">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Inter:wght@400;500;600;700&display=swap');
        .font-display { font-family: 'Inter', sans-serif; }
        .font-mono { font-family: 'JetBrains Mono', monospace; }
      `}</style>

      <div className="max-w-7xl mx-auto">
        <header className="mb-8">
          <h1 className="font-display text-4xl font-bold text-white mb-2">
            Book Scout AI v4
          </h1>
          <p className="text-gray-500 font-mono text-sm">
            Knowledge Graph + Best Models + Layer Decomposition
          </p>
          <div className="mt-4 flex gap-2">
            <span className="px-3 py-1 bg-purple-900/50 border border-purple-700 rounded-full text-xs text-purple-300">
              Qwen3-VL-72B
            </span>
            <span className="px-3 py-1 bg-pink-900/50 border border-pink-700 rounded-full text-xs text-pink-300">
              Qwen-Image-Layered
            </span>
            <span className="px-3 py-1 bg-cyan-900/50 border border-cyan-700 rounded-full text-xs text-cyan-300">
              Qwen3-235B Thinking
            </span>
            <span className="px-3 py-1 bg-amber-900/50 border border-amber-700 rounded-full text-xs text-amber-300">
              512GB Mac Studio
            </span>
          </div>
        </header>

        {/* Tab Navigation */}
        <div className="flex gap-1 mb-6 bg-gray-900/50 p-1 rounded-lg w-fit">
          {['pipeline', 'knowledge', 'layers', 'example'].map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-md font-mono text-sm transition-all ${
                activeTab === tab 
                  ? 'bg-white text-black' 
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* Pipeline View */}
        {activeTab === 'pipeline' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
              {/* Pass 1 */}
              <div className="bg-gradient-to-b from-purple-950/50 to-gray-900/50 border border-purple-800/50 rounded-xl p-5">
                <div className="flex items-center gap-2 mb-3">
                  <span className="w-6 h-6 bg-purple-600 rounded-full flex items-center justify-center text-xs font-bold">1</span>
                  <span className="font-display font-semibold text-purple-300">Extraction</span>
                </div>
                <div className="text-xs text-gray-400 mb-3">Qwen3-VL-72B</div>
                <ul className="text-sm text-gray-300 space-y-1.5">
                  <li className="flex items-start gap-2">
                    <span className="text-purple-400">→</span>
                    Title, author, publisher
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-purple-400">→</span>
                    Number line, print codes
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-purple-400">→</span>
                    Edition statement
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-purple-400">→</span>
                    Regions with bboxes
                  </li>
                </ul>
                <div className="mt-4 text-xs text-purple-400">Every scan</div>
              </div>

              {/* Pass 2 */}
              <div className="bg-gradient-to-b from-pink-950/50 to-gray-900/50 border border-pink-800/50 rounded-xl p-5">
                <div className="flex items-center gap-2 mb-3">
                  <span className="w-6 h-6 bg-pink-600 rounded-full flex items-center justify-center text-xs font-bold">2</span>
                  <span className="font-display font-semibold text-pink-300">Decomposition</span>
                </div>
                <div className="text-xs text-gray-400 mb-3">Qwen-Image-Layered</div>
                <ul className="text-sm text-gray-300 space-y-1.5">
                  <li className="flex items-start gap-2">
                    <span className="text-pink-400">→</span>
                    4-8 RGBA layers
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-pink-400">→</span>
                    Layer classification
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-pink-400">→</span>
                    Semantic mapping
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-pink-400">→</span>
                    Reference comparison
                  </li>
                </ul>
                <div className="mt-4 text-xs text-pink-400">Uncertain scans (~15%)</div>
              </div>

              {/* Pass 3 */}
              <div className="bg-gradient-to-b from-amber-950/50 to-gray-900/50 border border-amber-800/50 rounded-xl p-5">
                <div className="flex items-center gap-2 mb-3">
                  <span className="w-6 h-6 bg-amber-600 rounded-full flex items-center justify-center text-xs font-bold">3</span>
                  <span className="font-display font-semibold text-amber-300">Matching</span>
                </div>
                <div className="text-xs text-gray-400 mb-3">Knowledge Graph</div>
                <ul className="text-sm text-gray-300 space-y-1.5">
                  <li className="flex items-start gap-2">
                    <span className="text-amber-400">→</span>
                    Work identification
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-amber-400">→</span>
                    Edition candidates
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-amber-400">→</span>
                    Publisher rules
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-amber-400">→</span>
                    Printing determination
                  </li>
                </ul>
                <div className="mt-4 text-xs text-amber-400">Every scan</div>
              </div>

              {/* Pass 4 */}
              <div className="bg-gradient-to-b from-cyan-950/50 to-gray-900/50 border border-cyan-800/50 rounded-xl p-5">
                <div className="flex items-center gap-2 mb-3">
                  <span className="w-6 h-6 bg-cyan-600 rounded-full flex items-center justify-center text-xs font-bold">4</span>
                  <span className="font-display font-semibold text-cyan-300">Reasoning</span>
                </div>
                <div className="text-xs text-gray-400 mb-3">Qwen3-235B Thinking</div>
                <ul className="text-sm text-gray-300 space-y-1.5">
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400">→</span>
                    Contradiction analysis
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400">→</span>
                    Expert reasoning
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400">→</span>
                    Confidence scoring
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-cyan-400">→</span>
                    Context generation
                  </li>
                </ul>
                <div className="mt-4 text-xs text-cyan-400">Complex cases (~5%)</div>
              </div>
            </div>

            {/* Flow diagram */}
            <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-gray-300 mb-4">Decision Flow</h3>
              <div className="flex items-center gap-4 text-sm overflow-x-auto pb-2">
                <div className="flex-shrink-0 bg-purple-900/50 px-4 py-2 rounded-lg text-purple-300">
                  Scan
                </div>
                <span className="text-gray-600">→</span>
                <div className="flex-shrink-0 bg-purple-900/50 px-4 py-2 rounded-lg text-purple-300">
                  Extract
                </div>
                <span className="text-gray-600">→</span>
                <div className="flex-shrink-0 bg-amber-900/50 px-4 py-2 rounded-lg text-amber-300">
                  Match
                </div>
                <span className="text-gray-600">→</span>
                <div className="flex-shrink-0 bg-gray-800 px-4 py-2 rounded-lg text-gray-300 border border-gray-700">
                  conf &gt; 85%?
                </div>
                <div className="flex flex-col gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-green-500 text-xs">YES</span>
                    <span className="text-gray-600">→</span>
                    <div className="bg-green-900/50 px-3 py-1 rounded text-green-300 text-xs">
                      Return
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-red-500 text-xs">NO</span>
                    <span className="text-gray-600">→</span>
                    <div className="bg-pink-900/50 px-3 py-1 rounded text-pink-300 text-xs">
                      Decompose
                    </div>
                    <span className="text-gray-600">→</span>
                    <div className="bg-cyan-900/50 px-3 py-1 rounded text-cyan-300 text-xs">
                      Reason
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Knowledge Graph View */}
        {activeTab === 'knowledge' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-amber-400 mb-4">The Real Problem</h3>
              <p className="text-gray-400 text-sm mb-4">
                A copyright page might say "First Edition" but...
              </p>
              <ul className="space-y-2 text-sm">
                <li className="flex items-start gap-2 text-gray-300">
                  <span className="text-red-400">?</span>
                  Is it US first or UK first?
                </li>
                <li className="flex items-start gap-2 text-gray-300">
                  <span className="text-red-400">?</span>
                  First printing or 12th printing of first edition?
                </li>
                <li className="flex items-start gap-2 text-gray-300">
                  <span className="text-red-400">?</span>
                  Book Club Edition with identical typesetting?
                </li>
                <li className="flex items-start gap-2 text-gray-300">
                  <span className="text-red-400">?</span>
                  Different publisher rules for different eras?
                </li>
              </ul>
              <div className="mt-4 p-3 bg-amber-950/30 border border-amber-800/50 rounded-lg">
                <p className="text-amber-300 text-sm font-medium">
                  This is a knowledge graph problem, not just a vision problem.
                </p>
              </div>
            </div>

            <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-amber-400 mb-4">Knowledge Graph Structure</h3>
              <div className="space-y-3 font-mono text-sm">
                <div className="flex items-center gap-3">
                  <span className="w-20 text-gray-500">Work</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-gray-300">"Stranger in a Strange Land"</span>
                </div>
                <div className="flex items-center gap-3 pl-4">
                  <span className="w-16 text-gray-500">├ Edition</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-purple-300">US First (Putnam, 1961) ★</span>
                </div>
                <div className="flex items-center gap-3 pl-8">
                  <span className="w-12 text-gray-500">├ Print</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-green-300">1st ($800-5000)</span>
                </div>
                <div className="flex items-center gap-3 pl-8">
                  <span className="w-12 text-gray-500">├ Print</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-gray-300">2nd ($300-600)</span>
                </div>
                <div className="flex items-center gap-3 pl-8">
                  <span className="w-12 text-gray-500">└ Print</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-gray-300">3rd+ ($150-400)</span>
                </div>
                <div className="flex items-center gap-3 pl-4">
                  <span className="w-16 text-gray-500">├ Edition</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-blue-300">UK First (NEL, 1965)</span>
                </div>
                <div className="flex items-center gap-3 pl-4">
                  <span className="w-16 text-gray-500">└ Edition</span>
                  <span className="text-gray-400">→</span>
                  <span className="text-gray-400">Book Club (no price)</span>
                </div>
              </div>
              <div className="mt-4 text-xs text-gray-500">
                ★ = True First (first publication anywhere)
              </div>
            </div>

            <div className="lg:col-span-2 bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-amber-400 mb-4">Publisher-Specific Rules</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-gray-800/50 rounded-lg p-4">
                  <div className="text-sm font-medium text-gray-200 mb-2">G. P. Putnam's Sons</div>
                  <div className="text-xs text-gray-400 mb-2">1950-1970 era</div>
                  <ul className="text-xs text-gray-300 space-y-1">
                    <li>• Number line 1-10, first has "1"</li>
                    <li>• "First Edition" stated</li>
                    <li>• Print code: letter-letter (G-P = Jul 1961)</li>
                  </ul>
                </div>
                <div className="bg-gray-800/50 rounded-lg p-4">
                  <div className="text-sm font-medium text-gray-200 mb-2">Scribner's</div>
                  <div className="text-xs text-gray-400 mb-2">1930-1960 era</div>
                  <ul className="text-xs text-gray-300 space-y-1">
                    <li>• "A" on copyright page = first</li>
                    <li>• Scribner seal present</li>
                    <li>• No "First Edition" statement</li>
                  </ul>
                </div>
                <div className="bg-gray-800/50 rounded-lg p-4">
                  <div className="text-sm font-medium text-gray-200 mb-2">Random House</div>
                  <div className="text-xs text-gray-400 mb-2">Modern era</div>
                  <ul className="text-xs text-gray-300 space-y-1">
                    <li>• Number line, first has "2"</li>
                    <li>• "First Edition" + number line</li>
                    <li>• Full number line = first printing</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Layers View */}
        {activeTab === 'layers' && (
          <div className="space-y-6">
            <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-pink-400 mb-4">Layer Normalization Pipeline</h3>
              <p className="text-gray-400 text-sm mb-4">
                Qwen-Image-Layered outputs layers in arbitrary order. We classify each layer to canonical types:
              </p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {[
                  { type: 'NUMBER_LINE', color: 'green', desc: 'Printing indicator' },
                  { type: 'EDITION_STATEMENT', color: 'blue', desc: '"First Edition" etc' },
                  { type: 'PUBLISHER_LOGO', color: 'purple', desc: 'Publisher mark' },
                  { type: 'PRINTING_CODE', color: 'amber', desc: 'Letter codes' },
                  { type: 'BCE_INDICATOR', color: 'red', desc: 'Book club markers' },
                  { type: 'PRICE', color: 'cyan', desc: 'DJ price' },
                  { type: 'DAMAGE', color: 'gray', desc: 'Foxing, stains' },
                  { type: 'BACKGROUND', color: 'slate', desc: 'Paper texture' },
                ].map(layer => (
                  <div 
                    key={layer.type}
                    className={`bg-${layer.color}-950/30 border border-${layer.color}-800/50 rounded-lg p-3`}
                    style={{
                      backgroundColor: `rgb(${
                        layer.color === 'green' ? '20, 83, 45' :
                        layer.color === 'blue' ? '30, 58, 138' :
                        layer.color === 'purple' ? '88, 28, 135' :
                        layer.color === 'amber' ? '120, 53, 15' :
                        layer.color === 'red' ? '127, 29, 29' :
                        layer.color === 'cyan' ? '22, 78, 99' :
                        layer.color === 'gray' ? '55, 65, 81' :
                        '30, 41, 59'
                      }, 0.3)`
                    }}
                  >
                    <div className="font-mono text-xs text-gray-200">{layer.type}</div>
                    <div className="text-xs text-gray-400 mt-1">{layer.desc}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
                <h3 className="font-display font-semibold text-pink-400 mb-4">Why Layers Matter</h3>
                <div className="space-y-4">
                  <div className="flex items-start gap-3">
                    <span className="text-2xl">🔬</span>
                    <div>
                      <div className="text-sm font-medium text-gray-200">Surgical OCR</div>
                      <div className="text-xs text-gray-400">OCR on isolated text layer, no background noise</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <span className="text-2xl">🎯</span>
                    <div>
                      <div className="text-sm font-medium text-gray-200">Component Matching</div>
                      <div className="text-xs text-gray-400">Compare specific layers to reference library</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <span className="text-2xl">📊</span>
                    <div>
                      <div className="text-sm font-medium text-gray-200">Condition Assessment</div>
                      <div className="text-xs text-gray-400">Damage separates onto its own layer</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <span className="text-2xl">🧠</span>
                    <div>
                      <div className="text-sm font-medium text-gray-200">Precise Learning</div>
                      <div className="text-xs text-gray-400">Corrections at layer granularity</div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
                <h3 className="font-display font-semibold text-pink-400 mb-4">Reference Library</h3>
                <p className="text-gray-400 text-sm mb-4">
                  For each verified edition, we store decomposed layers as reference:
                </p>
                <div className="bg-gray-800/50 rounded-lg p-4 font-mono text-xs">
                  <div className="text-gray-500 mb-2">// Query: What does a Putnam first number line look like?</div>
                  <div className="text-green-400">SELECT layer_image FROM reference_layers</div>
                  <div className="text-green-400">WHERE edition_id = 'stranger-1961-putnam-1st'</div>
                  <div className="text-green-400">AND layer_type = 'NUMBER_LINE';</div>
                  <div className="mt-3 text-gray-500">// Returns: Reference image of "1 3 5 7 9 10 8 6 4 2"</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Example View */}
        {activeTab === 'example' && (
          <div className="space-y-6">
            <div className="bg-gray-900/30 border border-gray-800 rounded-xl p-6">
              <h3 className="font-display font-semibold text-cyan-400 mb-4">Example: UK First Edition Scan</h3>
              
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="space-y-4">
                  <div className="text-sm font-medium text-gray-300">Extracted Data:</div>
                  <div className="bg-gray-800/50 rounded-lg p-4 font-mono text-xs">
                    <div><span className="text-gray-500">title:</span> <span className="text-gray-200">"Stranger in a Strange Land"</span></div>
                    <div><span className="text-gray-500">author:</span> <span className="text-gray-200">"Robert A. Heinlein"</span></div>
                    <div><span className="text-gray-500">publisher:</span> <span className="text-blue-300">"New English Library"</span></div>
                    <div><span className="text-gray-500">year:</span> <span className="text-gray-200">"1965"</span></div>
                    <div><span className="text-gray-500">statement:</span> <span className="text-gray-200">"First published in Great Britain 1965"</span></div>
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="text-sm font-medium text-gray-300">Knowledge Graph Response:</div>
                  <div className="bg-amber-950/30 border border-amber-800/50 rounded-lg p-4">
                    <div className="text-amber-300 text-sm font-medium mb-2">⚠️ Important Context</div>
                    <div className="text-xs text-gray-300">
                      This is the <span className="text-blue-300">UK First Edition</span>, but the 
                      <span className="text-purple-300"> true first</span> was published in the US by 
                      G. P. Putnam's Sons in 1961 — <span className="text-amber-300">4 years earlier</span>.
                    </div>
                  </div>
                </div>
              </div>

              <div className="mt-6 bg-gray-800/30 rounded-lg p-6">
                <div className="text-sm font-medium text-gray-300 mb-4">Final Output:</div>
                <div className="bg-black/50 rounded-lg p-4 border border-gray-700">
                  <div className="flex items-start gap-4">
                    <span className="text-3xl">📖</span>
                    <div className="flex-1">
                      <div className="text-lg font-display font-semibold text-white">
                        Stranger in a Strange Land
                      </div>
                      <div className="text-sm text-gray-400">by Robert A. Heinlein</div>
                      
                      <div className="mt-3 flex items-center gap-2">
                        <span className="px-2 py-1 bg-blue-900/50 border border-blue-700 rounded text-xs text-blue-300">
                          UK First Edition
                        </span>
                        <span className="text-gray-500 text-xs">87% confidence</span>
                      </div>
                      
                      <div className="mt-3 text-sm">
                        <span className="text-gray-400">Estimated value:</span>
                        <span className="text-green-400 ml-2">$50 - $200</span>
                      </div>
                      
                      <div className="mt-4 p-3 bg-amber-950/30 border border-amber-800/50 rounded">
                        <div className="text-amber-300 text-xs font-medium mb-1">Context</div>
                        <div className="text-xs text-gray-300">
                          While this is the first UK edition (New English Library, 1965), 
                          the true first edition was published by G. P. Putnam's Sons in the US in 1961.
                          US first editions command significantly higher prices ($800-$5000+).
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Footer */}
        <div className="mt-8 text-center text-xs text-gray-600">
          Architecture v4 • Best models + Knowledge graph + Layer decomposition
        </div>
      </div>
    </div>
  );
};

export default KnowledgeGraphArchitecture;
