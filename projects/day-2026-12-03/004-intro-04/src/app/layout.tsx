import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "간호사의 자기소개 페이지",
  description: "간호사 경력과 환자 돌봄 경험을 소개하고, 경험담을 검색할 수 있다. 방문자가 경험담에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
