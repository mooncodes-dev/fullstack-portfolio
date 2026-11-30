import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "텃밭 물주기 날씨 기록 페이지",
  description: "텃밭 물주기에 좋은 날씨와 강수량을 기록하고, 텃밭 사진을 파일로 업로드할 수 있다. 날짜로 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
